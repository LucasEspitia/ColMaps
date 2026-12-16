import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const dir = process.argv[2] ?? new URL('.', import.meta.url).pathname.replace(/^\/(?=[A-Z]:)/i, '');
const archive = process.argv[3];
const read = (name, root = dir) => JSON.parse(fs.readFileSync(path.join(root, name), 'utf8'));
const save = (name, value) => fs.writeFileSync(path.join(dir, name), value + '\n');
const data = read('dataset/results.json');
const submissions = read('submissions.json');
const pairs = read('pairs.json');
const scenarios = read('scenarios.json');
const valid = new Set(pairs.filter(p => p.valid).map(p => p.pair));
const key = x => x.runId + '/' + x.attempt;
const seconds = (start, end) => (Date.parse(end) - Date.parse(start)) / 1000;
const evidence = new Map(read('attempt-evidence.json').map(x => [x.id + '/' + x.attempt, x]));
const observed = new Map(data.runs.map(x => [key(x), x]));
assert.equal(valid.size, 30);
assert.equal(pairs.length, 32);
assert.equal(submissions.length, 64);
assert.equal(observed.size, 64);
assert.equal(data.entries.length, 64);
assert.equal(new Set(submissions.map(key)).size, 64);
const scenariosIds = scenarios.map(x => x.scenario);
const metrics = ['performance', 'accessibility', 'bestPractices', 'seo', 'lcpMs', 'cls', 'tbtMs', 'canvasVisibleMs'];
let zipFiles = 0;
let rawReports = 0;
let traces = 0;
const treeFiles = folder => fs.readdirSync(folder, { recursive: true, withFileTypes: true })
  .filter(x => x.isFile()).map(x => path.join(x.parentPath ?? x.path, x.name));
for (const [index, submission] of submissions.entries()) {
  const row = observed.get(key(submission));
  const entry = data.entries.find(x => x.run.id === submission.runId && x.run.run_attempt === submission.attempt);
  assert(entry);
  const source = scenarios.find(x => x.scenario === submission.scenario);
  const expectedRun = read('excluded-setup.json')[submission.scenario][submission.pipeline].runId;
  assert.equal(submission.runId, expectedRun);
  assert(submission.attempt > 1);
  for (const field of ['scenario', 'pipeline', 'pair', 'conclusion', 'submittedAt']) assert.equal(row[field], submission[field]);
  assert.equal(entry.run.head_sha, source.sha);
  assert.equal(row.headSha, source.sha);
  assert.equal(row.checkoutSha, entry.input.checkoutSha);
  assert.match(row.checkoutSha, /^[a-f0-9]{40}$/);
  assert.equal(entry.run.event, 'pull_request');
  const active = entry.jobs.filter(job => job.conclusion !== 'skipped');
  const start = active.map(j => j.started_at).sort()[0];
  const end = active.map(j => j.completed_at).sort().at(-1);
  assert.equal(row.firstJobStartedAt, start);
  assert.equal(row.lastJobCompletedAt, end);
  assert.equal(row.queueSeconds, seconds(submission.submittedAt, start));
  assert.equal(row.executionSeconds, seconds(start, end));
  const detections = entry.signals.map(signal => {
    const step = entry.jobs.find(j => j.name === signal.job).steps.find(x => x.name === signal.step);
    assert.equal(step.completed_at, signal.completedAt);
    return seconds(start, signal.completedAt);
  });
  assert.equal(row.firstDetectionSeconds, detections.length ? Math.min(...detections) : null);
  if (index) assert(Date.parse(submission.submittedAt) >= Date.parse(observed.get(key(submissions[index - 1])).lastJobCompletedAt));
  if (!archive) continue;
  const raw = path.join(archive, 'raw', row.pair, row.pipeline);
  assert.equal(read('run.json', raw).head_sha, source.sha);
  assert.equal(read('run.json', raw).run_attempt, row.attempt);
  assert.deepEqual(read('jobs.json', raw).jobs, entry.jobs);
  const inspection = read('inspection.json', raw);
  assert.equal(inspection.manifest.checkoutSha, row.checkoutSha);
  for (const job of active) {
    const log = fs.readFileSync(path.join(raw, 'job-' + job.id + '.log'), 'utf8');
    assert(log.includes(row.checkoutSha), 'Checkout SHA absent from job ' + job.id);
  }
  const artifacts = read('artifacts.json', raw);
  for (const artifact of artifacts) {
    assert(fs.statSync(path.join(raw, artifact.name + '.zip')).size > 0);
    zipFiles++;
  }
  const stages = evidence.get(key(row));
  if (stages.playwright === 'success' || stages.playwright === 'failure') {
    const testFiles = treeFiles(path.join(raw, 'playwright'));
    assert(testFiles.some(x => x.endsWith('results.json')));
    assert(testFiles.some(x => x.endsWith('index.html')));
    if (stages.playwright === 'failure') {
      assert(testFiles.some(x => x.endsWith('trace.zip')));
      traces++;
    }
  }
  if (stages.lighthouseCollection === 'success') {
    const folder = path.join(raw, 'lighthouse');
    const summary = read('summary.json', folder);
    assert.equal(summary.samples.length, 3);
    for (const sample of summary.samples) {
      const report = read(sample.json, folder);
      const matching = data.audits.find(x => key(x) === key(row) && x.reportJson === sample.json);
      assert(matching);
      assert(fs.statSync(path.join(folder, sample.html)).size > 0);
      assert.equal(report.categories.performance.score, matching.performance);
      assert.equal(report.categories.accessibility.score, matching.accessibility);
      assert.equal(report.categories['best-practices'].score, matching.bestPractices);
      assert.equal(report.categories.seo.score, matching.seo);
      for (const [field, audit] of Object.entries({ lcpMs: 'largest-contentful-paint', cls: 'cumulative-layout-shift', tbtMs: 'total-blocking-time' })) {
        assert.equal(report.audits[audit].numericValue, matching[field]);
      }
      assert.equal(sample.map.canvasVisibleMs, matching.canvasVisibleMs);
      rawReports++;
    }
    assert.deepEqual(read('assertion-results.json', folder), []);
    assert.equal(stages.canvasAssertion, row.scenario === 'S4' ? 'failure' : 'success');
  }
}
for (const pair of pairs) {
  const arms = data.runs.filter(x => x.pair === pair.pair);
  assert.equal(arms.length, 2);
  assert.equal(arms[0].checkoutSha, arms[1].checkoutSha);
  assert.equal(arms[0].headSha, arms[1].headSha);
}
for (const scenario of scenariosIds) assert.equal(pairs.filter(p => p.valid && p.scenario === scenario).length, 6);

function stats(values) {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!sorted.length) return { n: 0 };
  function quantile(p) {
    const i = (sorted.length - 1) * p;
    const lower = Math.floor(i);
    return sorted[lower] + (i - lower) * (sorted[Math.ceil(i)] - sorted[lower]);
  }
  return { n: sorted.length, median: quantile(.5), min: sorted[0], max: sorted.at(-1), iqr: quantile(.75) - quantile(.25) };
}
const rows = scenariosIds.flatMap(scenario => ['baseline', 'advanced'].map(pipeline => {
  const runs = data.runs.filter(x => valid.has(x.pair) && x.scenario === scenario && x.pipeline === pipeline);
  return { scenario, pipeline, n: runs.length, detections: runs.filter(x => x.firstDetectionSeconds !== null).length,
    execution: stats(runs.map(x => x.executionSeconds)), queue: stats(runs.map(x => x.queueSeconds)),
    detectionLatency: stats(runs.map(x => x.firstDetectionSeconds)) };
}));
const clean = pairs.filter(x => x.scenario === 'S0' && x.valid);
const paired = stats(clean.map(p => data.runs.find(x => x.pair === p.pair && x.pipeline === 'advanced').executionSeconds -
  data.runs.find(x => x.pair === p.pair && x.pipeline === 'baseline').executionSeconds));
const perPair = p => data.audits.filter(x => x.pair === p);
const summarize = (p, metric) => stats(perPair(p).map(x => x[metric])).median;
const canvasDelta = stats(clean.map(p => summarize(pairs.find(x => x.block === p.block && x.valid && x.scenario === 'S4').pair, 'canvasVisibleMs') -
  summarize(p.pair, 'canvasVisibleMs')));
const browser = Object.fromEntries(['S0','S3','S4'].map(scenario => [scenario, Object.fromEntries(metrics.map(metric => [
  metric, stats(pairs.filter(p => p.valid && p.scenario === scenario).map(p => summarize(p.pair, metric)))
]))]));
const aria = [...evidence.values()].filter(x => x.scenario === 'S3' && valid.has(x.pair)).flatMap(x => x.aria ?? []);
assert.equal(aria.length, 18);
assert(aria.every(x => x.score === 1 && x.failingNodes === 0));
save('statistics.json', JSON.stringify({ rows, cleanPairedOverheadSeconds: paired,
  cleanDifferenceOfMediansSeconds: rows[1].execution.median - rows[0].execution.median,
  browser, withinBlockCanvasDeltaMs: canvasDelta, s3AriaSamples: aria.length }, null, 2));

const fmt = (x, scale = 1, digits = 2) => x.n ? [x.median, x.min, x.max, x.iqr]
  .map(v => (v / scale).toFixed(digits)).join('|').replace(/^([^|]+)\|([^|]+)\|([^|]+)\|(.+)$/, '$1 [$2--$3]; $4') : '--';
const stack = (x, scale, digits) => {
  const [spread, iqr] = fmt(x, scale, digits).split('; ');
  return '\\shortstack{' + spread.replace(/^([^ ]+) (.*)$/, '$1\\\\\\relax $2') + '\\\\IQR ' + iqr + '}';
};
const labels = ['None', 'Backend unit test', 'Playwright', 'None', 'Canvas readiness gate'];
const outcomes = ['Both passed', 'Both blocked', 'Advanced blocked', 'Both missed', 'Advanced blocked'];
function table(file, cols, head, lines, caption) {
  save('tables/' + file + '.tex', [
    '\\begin{table}[htbp]', '\\centering', '\\small', '\\caption{' + caption + '}', '\\label{tab:rq3-' + file + '}',
    '\\begin{tabular}{' + cols + '}', '\\hline', head + ' \\\\', '\\hline',
    ...lines.map(line => line.join(' & ') + ' \\\\'), '\\hline', '\\end{tabular}', '\\end{table}'
  ].join('\n'));
}
table('a-detection','lllll','Scenario & Baseline & Advanced & Detector & Outcome',
  scenariosIds.map((id,i) => [id, rows[2*i].detections + '/6', rows[2*i+1].detections + '/6', labels[i], outcomes[i]]),
  'Regression detections. S0 counts false positives.');
table('b-cost','lll','S0 measure & Execution (s) & Queue (s)',
  [['Baseline',fmt(rows[0].execution),fmt(rows[0].queue)], ['Advanced',fmt(rows[1].execution),fmt(rows[1].queue)],
    ['Paired overhead',fmt(paired),'--']], 'Clean CI cost. Values are median [minimum--maximum] and IQR.');
table('c-latency','lll','Scenario & Baseline (s) & Advanced (s)',
  scenariosIds.slice(1).map((id,i) => [id, ...rows.slice(2*i+2,2*i+4).map(r => r.detectionLatency.n ? fmt(r.detectionLatency) : 'Undetected')]),
  'Latency to first relevant detection. Values are median [minimum--maximum] and IQR.');
table('d-browser','llll','Measure & S0 & S3 & S4',
  [['Performance', 'performance',1,2],['Accessibility','accessibility',1,2],['LCP (ms)','lcpMs',1,1],
    ['CLS','cls',1,4],['TBT (ms)','tbtMs',1,1],['Canvas (s)','canvasVisibleMs',1000,2]]
    .map(([label,metric,scale,digits]) => [label,...['S0','S3','S4'].map(id => stack(browser[id][metric],scale,digits))]),
  'Browser results across six attempt medians per scenario. Cells show median [minimum--maximum] and IQR. All 18 S3 aria-hidden-focus samples passed.');
console.log(JSON.stringify({ attempts: submissions.length, validPairs: valid.size, lighthouseSamples: data.audits.length, zipFiles, rawReports, traces, paired, canvasDelta }));
