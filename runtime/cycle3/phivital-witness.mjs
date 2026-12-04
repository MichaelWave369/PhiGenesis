// Opt-in, offline PhiVital export. No transport or recovery authority.
import {createHash} from 'node:crypto';
import {VERSION,UNITS,uint,must,isHash} from './protocol.mjs';
const digest=x=>createHash('sha256').update(x).digest('hex');
export function exportVitalWitness(report,{entity,now,intervalMs=1000}={}){
  must(typeof entity==='string' && /^external-[A-Za-z0-9_.:-]{1,87}$/.test(entity),'external entity required');
  must(uint(now)&&uint(intervalMs)&&intervalMs>=1&&intervalMs<=86400000,'observation time/interval');
  must(report?.schema===VERSION && report.authority==='NONE' && report.release==='BLOCKED','supported v1 research inspection only');
  must(typeof report.session==='string'&&/^[a-f0-9-]{36}$/.test(report.session)&&isHash(report.head),'session identity');
  must(uint(report.journal?.records)&&report.journal.records>0&&typeof report.journal.externalHeadPin==='boolean','journal witness');
  const totals={};
  for(const bucket of ['reserved','measured','uncertain','unused','open']){
    must(report.totals?.[bucket] && UNITS.every(u=>uint(report.totals[bucket][u])),'accounting witness');
    totals[bucket]=Object.fromEntries(UNITS.map(u=>[u,report.totals[bucket][u]]));
  }
  for(const u of UNITS)must(totals.reserved[u]===totals.measured[u]+totals.uncertain[u]+totals.unused[u]+totals.open[u],'resource conservation');
  const pinned=report.journal.externalHeadPin;
  const sequence=report.journal.records;
  const id=digest(report.session+':'+report.head+':identity');
  return {schema:'phigenesis.phivital-witness.v1',authority:'NONE',release:'BLOCKED',
    session:report.session,sequence,status:report.status,
    pending:report.pending?{started:report.pending.started===true}:null,
    resource_units:[...UNITS],totals,
    limits:['Self-report from local authenticated inspection; not independent attestation','No interval progress or remaining global budget inferred','Repeated journal head is not a new event','No permission or recovery grant'],
    envelope:{schema_version:1,adapter:'phigenesis',observation:{
      schema_version:1,id:'pg-'+id,evidence_id:'ev-pg-'+id,entity,session:report.session,
      vital:'cognitive.identity',metric:'primary',value:pinned?1:null,unit:'ratio',
      timestamp_ms:now,interval_ms:intervalMs,sequence,quality:pinned?'GOOD':'UNVERIFIED',
      evidence_class:'SELF_REPORTED',provenance:{source:'phigenesis',method:'cycle3-v1-inspect-external-head-check',reference:'journal-witness-sha256:'+id},
      uncertainty:null,applicable:true
    }}
  };
}
