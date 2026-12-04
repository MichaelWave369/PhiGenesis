import test from 'node:test';
import assert from 'node:assert/strict';
import {VERSION,BUDGET,hash,replay} from '../../runtime/cycle3/protocol.mjs';
import {exportVitalWitness} from '../../runtime/cycle3/phivital-witness.mjs';
const header={kind:'header',schema:VERSION,session:'00000000-0000-4000-8000-000000000000',sourceHash:'a'.repeat(64),authority:'NONE',budget:{...BUDGET}};
const reserve={schema:VERSION,authority:'NONE',kind:'reserve',id:1,stage:'memory',inputHash:hash(null),budget:{...BUDGET}};
const start={schema:VERSION,authority:'NONE',kind:'start',id:1};
const fixture=(records,pinned=false)=>({...replay(records),head:hash(records),journal:{records:records.length,externalHeadPin:pinned}});
const options={entity:'external-genesis',now:1796334012000};
test('unpinned identity remains unknown and export has no authority',()=>{
 const x=exportVitalWitness(fixture([header]),options);
 assert.equal(x.envelope.observation.value,null);assert.equal(x.envelope.observation.quality,'UNVERIFIED');
 assert.equal(x.envelope.observation.evidence_class,'SELF_REPORTED');assert.equal(x.authority,'NONE');
 assert.equal(x.release,'BLOCKED');assert.equal(x.envelope.adapter,'phigenesis');
});
test('one pinned head check is a self-reported identity witness, not overall health',()=>{
 const x=exportVitalWitness(fixture([header],true),options);
 assert.equal(x.envelope.observation.value,1);assert.equal(x.envelope.observation.vital,'cognitive.identity');
 assert.equal(x.envelope.observation.evidence_class,'SELF_REPORTED');
 assert.deepEqual(x,exportVitalWitness(fixture([header],true),options));
});
test('native protocol replay preserves open versus uncertain units',()=>{
 const a=exportVitalWitness(fixture([header,reserve]),options),b=exportVitalWitness(fixture([header,reserve,start]),options);
 assert.equal(a.totals.open.workerCalls,1);assert.equal(a.totals.uncertain.workerCalls,0);
 assert.equal(b.totals.open.workerCalls,0);assert.equal(b.totals.uncertain.workerCalls,1);
 assert.equal(b.pending.started,true);assert.equal(b.totals.measured.workerCalls,0);
 assert.notEqual(a.envelope.observation.id,b.envelope.observation.id);
});
test('reject wrong authority/schema/entity and nonconserved accounting',()=>{
 const r=fixture([header]);
 for(const bad of [{...r,authority:'LIVE'},{...r,schema:'future'},{...r,totals:{...r.totals,reserved:{...r.totals.reserved,workerCalls:1}}}])assert.throws(()=>exportVitalWitness(bad,options));
 assert.throws(()=>exportVitalWitness(r,{...options,entity:'arc-369'}));
 assert.throws(()=>exportVitalWitness(r,{...options,now:-1}));
});
test('only allowlisted metadata is exported',()=>{
 const r={...fixture([header]),artifacts:{secret:'DO_NOT_EXPORT'},lock:{token:'DO_NOT_EXPORT'},key:'DO_NOT_EXPORT'};
 assert.ok(!JSON.stringify(exportVitalWitness(r,options)).includes('DO_NOT_EXPORT'));
});
