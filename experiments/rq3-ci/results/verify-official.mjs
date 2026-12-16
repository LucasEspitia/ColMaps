
import fs from 'node:fs';
import path from 'node:path';
const dir = process.argv[2];
const read = file => JSON.parse(fs.readFileSync(path.join(dir,file), 'utf8'));
const report = {};
const q = read('submissions.json');
const manifest = read('manifest.json');
const pairs = read('pairs.json');
const freeze = read('freeze.json');
const spec = read('scenarios.json');
const setup = read('excluded-setup.json');
const dataset = read('dataset/results.json');
const fail = message => { throw new Error(message); };
if (manifest.runs.length !== q.length || dataset.runs.length !== q.length) fail('Attempt count differs');
const keys = new Set();
let previousEnd = null;
for (const item of q) {
  const key = `${item.runId}/${item.attempt}`;
  if (keys.has(key) || item.attempt === 1 || item.state !== 'archived') fail('Duplicate, setup or unarchived attempt ' + key);
  keys.add(key);
  const original = setup[item.scenario][item.pipeline];
  const source = spec.find(row => row.scenario === item.scenario);
  const row = dataset.runs.find(row => row.runId === item.runId && row.attempt === item.attempt);
  if (!row || item.runId !== original.runId || item.sourceSha !== source.sha || row.headSha !== source.sha ||
      row.pair !== item.pair || row.pipeline !== item.pipeline || row.scenario !== item.scenario ||
      row.event !== 'pull_request' || item.conclusion !== row.conclusion) fail('Provenance mismatch ' + key);
  const rawDir = `raw/${item.pair}/${item.pipeline}`;
  const run = read(rawDir + '/run.json');
  if (previousEnd && Date.parse(item.submittedAt) < Date.parse(previousEnd)) fail('Overlapping submissions at ' + key);
  previousEnd = row.lastJobCompletedAt ?? run.updated_at;
}
for (let i = 0; i < freeze.order.length; i++) {
  const block = i + 1;
  const rows = pairs.filter(pair => pair.block === block);
  const original = rows.filter(pair => !pair.retry);
  if (original.map(row => row.scenario.slice(1)).join('') !== freeze.order[i]) fail('Block order ' + block);
  const active = q.filter(item => item.block === block);
  for (const pair of rows) {
    const observed = active.filter(item => item.pair === pair.pair);
    const first = (block + Number(pair.scenario.slice(1))) % 2 ? 'baseline' : 'advanced';
    if (observed.length !== 2 || observed[0].pipeline !== first || observed[0].sourceSha !== observed[1].sourceSha) fail('Pair order or source ' + pair.pair);
    if (pair.retry && (pair.retry > 2 || !rows.some(r => r.scenario === pair.scenario && r.retry === pair.retry - 1 && !r.valid))) fail('Replacement eligibility ' + pair.pair);
  }
}
const valid = pairs.filter(pair => pair.valid);
report.workflows = q.length;
report.validPairs = valid.length;
report.invalidPairs = pairs.filter(pair => !pair.valid);
report.validPairsByScenario = Object.fromEntries(spec.map(({scenario}) => [scenario, valid.filter(pair => pair.scenario === scenario).length]));
report.samples = dataset.audits.length;
report.firstSubmittedAt = q[0].submittedAt;
report.lastJobCompletedAt = previousEnd;
fs.writeFileSync(path.join(dir,'verification.json'), JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
