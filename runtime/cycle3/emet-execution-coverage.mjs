// EMET E3: read-only coverage receipt over existing Cycle III APIs.
// Never advances, repairs, checkpoints, executes or grants authority.
import {inspect,protectedRead} from './session.mjs';
import {hash,must,isHash,uint} from './protocol.mjs';

export async function executionCoverage(directory,key,{checkpoint,policy,transport,expectedHead,timeoutMs}={}){
  must(expectedHead===undefined||isHash(expectedHead),'invalid external head pin');
  const before=inspect(directory,key,expectedHead);
  must(!before.lock,'writer present; use a quiescent session');
  const proof=await protectedRead(directory,key,{checkpoint,policy,transport,expectedHead:before.head,timeoutMs});
  // Pin the same authenticated local head across the asynchronous witness call.
  const after=inspect(directory,key,before.head);
  must(!after.lock,'writer present after witness call');
  must(after.session===before.session&&after.journal.records===before.journal.records&&after.head===before.head,'session changed during read');
  const n=after.journal.records,p=proof.protectedRecords,t=proof.unprotectedTailRecords;
  must(proof.schema==='PhiGenesis.ProtectedContinuityRead.v1'&&proof.authority==='NONE'
    &&proof.executionAuthority===false&&proof.release==='BLOCKED'
    &&uint(p)&&p>0&&uint(t)&&p+t===n&&isHash(proof.checkpointDigest),'coverage mismatch');
  const pending=after.pending?{
    scope:after.pending.scope??'core',stage:after.pending.stage,id:after.pending.id,
    state:after.pending.started?'STARTED_UNCERTAIN':'RESERVED_NOT_STARTED'
  }:null;
  return {schema:'PhiGenesis.EMET.ExecutionCoverage.v1',authority:'NONE',executionAuthority:false,release:'BLOCKED',
    session:after.session,observedHead:after.head,records:n,protectedRecords:p,unprotectedTailRecords:t,
    checkpointDigest:proof.checkpointDigest,proofDigests:proof.proofDigests,
    coverage:t===0?'WITNESS_COVERS_OBSERVED_HEAD':'WITNESS_PREFIX_ONLY',
    externalExactHeadMatched:expectedHead!==undefined,
    localStatus:after.status,pending,abandoned:after.abandoned,
    accountingDigest:hash({core:after.totals,activities:after.activityTotals??null}),
    administration:proof.administration,
    limitation:'Observed local state only; external pin custody and independent witness administration not established'};
}
