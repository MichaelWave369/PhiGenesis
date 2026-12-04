import {inspect} from './session.mjs';
import {exportVitalWitness} from './phivital-witness.mjs';
try {
  const [directory,entity,...extra]=process.argv.slice(2);
  if(!directory||!entity||extra.length)throw Error('Usage: node runtime/cycle3/export-phivital.mjs DIR external-ENTITY');
  const raw=process.env.PHIGENESIS_CHECKPOINT_KEY;
  if(!/^[a-f0-9]{64}$/.test(raw??''))throw Error('PHIGENESIS_CHECKPOINT_KEY must contain 32 bytes as lowercase hex');
  const report=inspect(directory,Buffer.from(raw,'hex'),process.env.PHIGENESIS_EXPECTED_MAC);
  process.stdout.write(JSON.stringify(exportVitalWitness(report,{entity,now:Date.now()}))+'\n');
} catch {
  // Avoid printing keys, paths, journal contents or private error details.
  console.error('PhiVital export refused; inspect the session separately using the native CLI.');
  process.exitCode=1;
}
