// Native journal + real Cycle III read path + pinned PocketMesh R11 witness.
// Synthetic session header, no worker or actual provider execution.
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,writeFileSync,readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {generateKeyPairSync} from 'node:crypto';
import {createJournal,openJournal} from '../../runtime/journal-disk-v10-rc2.mjs';
import {VERSION,BUDGET,hash} from '../../runtime/cycle3/protocol.mjs';
import {VERSION2} from '../../runtime/cycle3/activities.mjs';
import {PHASE2_PINS,configCheck} from '../../runtime/cycle3/sources.mjs';
import {checkpointView,inspect} from '../../runtime/cycle3/session.mjs';
import {makeCheckpoint,referenceWitness,TRUST} from '../../runtime/cycle3/continuity.mjs';
import {executionCoverage} from '../../runtime/cycle3/emet-execution-coverage.mjs';

test('EMET E3 native protected prefix and uncertain tail',async()=>{
  assert.ok(process.env.EMET_MESH_ROOT,'explicit pinned native PocketMesh checkout required');
  const root=mkdtempSync(join(tmpdir(),'emet-e3-'));
  try{
    const key=Buffer.alloc(32,7),file=join(root,'research.journal');
    const config=configCheck({schema:VERSION2,authority:'NONE',python:process.execPath,
      roots:Object.fromEntries(Object.keys(PHASE2_PINS).map(n=>[n,n==='NBGPocketMesh'?resolve(process.env.EMET_MESH_ROOT):root]))});
    // Fixture-only metadata, not source-manifest qualification. No initialize/worker.
    const manifest={fixture:'emet-e3'},preflight={authority:'NONE'};
    const sourceHash=hash({config,manifest,preflight});
    writeFileSync(join(root,'config.json'),JSON.stringify(config));
    writeFileSync(join(root,'sources.json'),JSON.stringify({manifest,preflight,hash:hash(manifest)}));
    const journal=createJournal(file,key,{kind:'header',schema:VERSION2,session:'00000000-0000-4000-8000-000000000369',sourceHash,authority:'NONE',budget:{...BUDGET}});
    const prefix=readFileSync(file);
    const pair=generateKeyPairSync('ed25519');
    const policy={schema:TRUST,witnessId:'emet-e3',epoch:1,currentKeyId:'fixture-key',
      keys:{'fixture-key':{publicKeyPem:pair.publicKey.export({type:'spki',format:'pem'}),state:'active'}}};
    const transport=await referenceWitness({root:config.roots.NBGPocketMesh,directory:join(root,'witness'),policy,privateKey:pair.privateKey});
    const cp=makeCheckpoint(checkpointView(root,key),null,policy);
    await transport.commit(cp,journal.heads);
    const options={checkpoint:cp,policy,transport};
    const read=extra=>executionCoverage(root,key,{...options,...extra});
    const full=await read();
    assert.equal(full.coverage,'WITNESS_COVERS_OBSERVED_HEAD');assert.equal(full.records,1);
    assert.equal(full.externalExactHeadMatched,false);assert.equal(full.release,'BLOCKED');
    const reserve={schema:VERSION,authority:'NONE',kind:'reserve',id:1,stage:'memory',inputHash:hash(null),budget:{...BUDGET}};
    journal.append(reserve);
    const reserved=await read();
    assert.equal(reserved.pending.state,'RESERVED_NOT_STARTED');assert.equal(reserved.unprotectedTailRecords,1);
    const start={schema:VERSION,authority:'NONE',kind:'start',id:1};
    journal.append(start);
    const current=inspect(root,key),currentBytes=readFileSync(file);
    const uncertain=await read({expectedHead:current.head});
    assert.equal(uncertain.coverage,'WITNESS_PREFIX_ONLY');assert.equal(uncertain.protectedRecords,1);
    assert.equal(uncertain.unprotectedTailRecords,2);assert.equal(uncertain.pending.state,'STARTED_UNCERTAIN');
    assert.equal(uncertain.externalExactHeadMatched,true);assert.equal(uncertain.executionAuthority,false);
    assert.deepEqual(readFileSync(file),currentBytes);
    await assert.rejects(read({expectedHead:'0'.repeat(64)}));
    await assert.rejects(read({transport:{attest:async()=>{throw Error('offline')}}}));
    await assert.rejects(read({policy:{...policy,epoch:2}}));
    writeFileSync(file,prefix);
    await assert.rejects(read({expectedHead:current.head}));
    const rolledBack=await read();
    assert.equal(rolledBack.records,1);assert.equal(rolledBack.coverage,'WITNESS_COVERS_OBSERVED_HEAD');
    assert.equal(rolledBack.externalExactHeadMatched,false); // witness prefix alone cannot detect suffix rollback
    writeFileSync(file,currentBytes);
    const changed={attest:async(nonce,opts)=>{
      const proof=await transport.attest(nonce,opts);
      openJournal(file,key).append({schema:VERSION,authority:'NONE',kind:'abandon',id:1,reason:'fixture interruption'});
      return proof;
    }};
    await assert.rejects(read({transport:changed}),/journal head pin/);
    const abandoned=await read();
    assert.equal(abandoned.abandoned,true);assert.equal(abandoned.pending,null);
    assert.equal(abandoned.unprotectedTailRecords,3);assert.equal(abandoned.localStatus,'INCOMPLETE_ABANDONED');
    assert.equal(inspect(root,key).totals.uncertain.workerCalls,1);
    writeFileSync(file,Buffer.concat([readFileSync(file),Buffer.from('incomplete')]));
    await assert.rejects(read(),/incomplete journal tail/);
  }finally{rmSync(root,{recursive:true,force:true});}
});
