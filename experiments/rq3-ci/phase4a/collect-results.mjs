import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';

const [manifestPath, output] = process.argv.slice(2);
if (!manifestPath || !output) throw new Error('Usage: node collect-results.mjs manifest.json output-dir');
const readJson = async (path) => JSON.parse(await readFile(path, 'utf8'));
const manifest = await readJson(manifestPath);
const { repository, runs } = manifest;
if (!/^[\w.-]+\/[\w.-]+$/.test(repository) || !Array.isArray(runs) || !runs.length) {
  throw new Error('Manifest needs a GitHub owner/repository and at least one run');
}
const root = `https://api.github.com/repos/${repository}`;
const headers = { Accept: 'application/vnd.github+json' };
if (process.env.GH_TOKEN) headers.Authorization = `Bearer ${process.env.GH_TOKEN}`;
async function api(path) {
  const response = await fetch(root + path, { headers, signal: AbortSignal.timeout(30_000) });
  if (!response.ok) throw new Error(`GitHub HTTP ${response.status} for ${path}`);
  return response.json();
}

const seconds = (start, end) =>
  start && end && Number.isFinite(Date.parse(end) - Date.parse(start))
    ? (Date.parse(end) - Date.parse(start)) / 1000 : null;
const csv = (rows) => {
  if (!rows.length) return '';
  const columns = Object.keys(rows[0]);
  const quote = (value) => '"' + String(value ?? '').replaceAll('"', '""') + '"';
  return [columns, ...rows.map((row) => columns.map((column) => row[column]))]
    .map((row) => row.map(quote).join(',')).join('\n') + '\n';
};
const expectedWorkflow = { baseline: 'ColMaps CI', advanced: 'ColMaps Advanced CI' };
const durationRow = (step) => ({
  startedAt: step.started_at, completedAt: step.completed_at,
  durationSeconds: step.conclusion === 'skipped' ? null : seconds(step.started_at, step.completed_at),
  conclusion: step.conclusion,
});
const entries = [];
const runRows = [];
const jobRows = [];
const stepRows = [];
const auditRows = [];
const seen = new Set();
for (const input of runs) {
  const { runId, attempt, pipeline, scenario, pair, submittedAt, assessment, checkoutSha } = input;
  const key = `${runId}/${attempt}`;
  if (!Number.isSafeInteger(runId) || runId < 1 || !Number.isSafeInteger(attempt) || attempt < 1 ||
      !Object.hasOwn(expectedWorkflow, pipeline) || !/^S[0-4]$/.test(scenario) ||
      !pair || !Number.isFinite(Date.parse(submittedAt)) || seen.has(key) ||
      (checkoutSha != null && !/^[0-9a-f]{40}$/.test(checkoutSha)) ||
      !assessment || !['valid', 'invalid'].includes(assessment.validity) ||
      !Array.isArray(assessment.signals) || !assessment.evidence) {
    throw new Error(`Invalid or duplicate manifest entry ${key}`);
  }
  seen.add(key);
  const path = `/actions/runs/${runId}/attempts/${attempt}`;
  const [run, jobList] = await Promise.all([api(path), api(path + '/jobs?per_page=100')]);
  const { jobs, total_count: totalCount } = jobList;
  if (run.name !== expectedWorkflow[pipeline] || run.run_attempt !== attempt ||
      run.status !== 'completed' || jobs.length !== totalCount) {
    throw new Error(`Unexpected workflow, attempt, incomplete run or truncated job list for ${key}`);
  }
  const ids = { scenario, pair, pipeline, runId, attempt };
  const activeJobs = jobs.filter((job) => job.conclusion !== 'skipped');
  const firstStart = activeJobs.map((job) => job.started_at).filter(Boolean).sort()[0] ?? null;
  const lastEnd = activeJobs.map((job) => job.completed_at).filter(Boolean).sort().at(-1) ?? null;
  const signals = assessment.signals.map((signal) => {
    const step = jobs.find((job) => job.name === signal.job)?.steps.find((item) => item.name === signal.step);
    const expected = signal.kind === 'blocking' ? ['failure'] : ['success', 'failure'];
    if (!['blocking', 'warning'].includes(signal.kind) || !signal.evidence || !step?.completed_at ||
        !expected.includes(step.conclusion)) throw new Error(`Signal does not match step evidence in ${key}`);
    return { ...signal, completedAt: step.completed_at };
  }).sort((a, b) => a.completedAt.localeCompare(b.completedAt));
  const first = signals[0];
  const outcome = assessment.validity === 'invalid' ? 'invalid' :
    signals.some((signal) => signal.kind === 'blocking') ? 'blocking' :
    signals.length ? 'warning' : assessment.measuredDegradation ? 'measured_only' :
    scenario === 'S0' ? 'clean_pass' : 'undetected';
  if (assessment.validity === 'valid' &&
      (outcome === 'blocking' ? run.conclusion !== 'failure' : run.conclusion !== 'success')) {
    throw new Error(`Unexpected overall conclusion in ${key}. Review unrelated failures before marking the run valid.`);
  }
  const queueSeconds = seconds(submittedAt, firstStart);
  if (queueSeconds < 0) throw new Error(`Submission is later than the first job in ${key}`);
  runRows.push({
    ...ids, headSha: run.head_sha, checkoutSha, event: run.event, submittedAt,
    githubRunStartedAt: run.run_started_at, firstJobStartedAt: firstStart, lastJobCompletedAt: lastEnd,
    queueSeconds, executionSeconds: seconds(firstStart, lastEnd), conclusion: run.conclusion,
    outcome, assessedEvidence: assessment.evidence, firstDetectionJob: first?.job,
    firstDetectionStep: first?.step, firstDetectionKind: first?.kind,
    firstDetectionSeconds: assessment.validity === 'valid' ? seconds(firstStart, first?.completedAt) : null,
  });
  for (const job of jobs) {
    const jobIds = { ...ids, job: job.name, jobId: job.id };
    jobRows.push({ ...jobIds, ...durationRow(job), runner: job.runner_name, labels: job.labels.join('|') });
    for (const step of job.steps) stepRows.push({ ...jobIds, step: step.name, ...durationRow(step) });
  }
  let lighthouse = null;
  if (input.lighthouseDir) {
    const dir = resolve(dirname(manifestPath), input.lighthouseDir);
    const artifactJson = async (name) => {
      try {
        return await readJson(join(dir, name));
      } catch (error) {
        if (error.code === 'ENOENT' && assessment.validity === 'invalid') return null;
        throw error;
      }
    };
    lighthouse = {
      summary: await artifactJson('summary.json'),
      assertions: await artifactJson('assertion-results.json'),
      canvas: await artifactJson('canvas-assertion.json'),
    };
    const summary = lighthouse.summary;
    if (pipeline !== 'advanced' || (summary &&
        (String(summary.github.runId) !== String(runId) || Number(summary.github.runAttempt) !== attempt ||
          (checkoutSha && summary.github.sha !== checkoutSha)))) {
      throw new Error(`Lighthouse artifact does not match the checkout or attempt in ${key}`);
    }
    const samples = summary?.samples ?? [];
    if (assessment.validity === 'valid' &&
        (samples.length !== 3 || samples.some((sample) => new URL(sample.url).pathname !== '/map'))) {
      throw new Error(`Lighthouse artifact does not match the map-only protocol in ${key}`);
    }
    for (const [index, sample] of samples.entries()) {
      auditRows.push({
        ...ids, validity: assessment.validity, sample: index + 1, url: sample.url, fetchTime: sample.fetchTime,
        reportJson: sample.json, performance: sample.categories.performance,
        accessibility: sample.categories.accessibility, bestPractices: sample.categories['best-practices'],
        seo: sample.categories.seo, lcpMs: sample.labMetrics['largest-contentful-paint'].value,
        cls: sample.labMetrics['cumulative-layout-shift'].value,
        tbtMs: sample.labMetrics['total-blocking-time'].value,
        canvasVisibleMs: sample.map?.canvasVisibleMs,
        poiCount: sample.map?.fixturePoiCount, auditDurationMs: sample.durationMs,
      });
    }
  }
  if (pipeline === 'advanced' && assessment.validity === 'valid' &&
      jobs.some((job) => job.steps.some((step) =>
        step.name === 'Collect Lighthouse samples' && step.conclusion === 'success')) && !lighthouse) {
    throw new Error(`Missing Lighthouse evidence for ${key}`);
  }
  entries.push({ input, run, jobs, signals, lighthouse });
}

const pairs = new Map();
for (const row of runRows) {
  const key = row.scenario + '/' + row.pair;
  const rows = pairs.get(key) ?? [];
  if (rows.some((existing) => existing.pipeline === row.pipeline)) throw new Error(`Duplicate arm for pair ${key}`);
  rows.push(row);
  pairs.set(key, rows);
}
for (const [key, rows] of pairs) {
  if (rows.length === 2 && (rows[0].headSha !== rows[1].headSha || rows[0].event !== rows[1].event ||
      (rows[0].checkoutSha && rows[1].checkoutSha && rows[0].checkoutSha !== rows[1].checkoutSha))) {
    throw new Error(`Source or event mismatch in pair ${key}`);
  }
}
await mkdir(output, { recursive: true });
await writeFile(join(output, 'results.json'),
  JSON.stringify({ repository, entries, runs: runRows, jobs: jobRows, steps: stepRows, audits: auditRows }, null, 2) + '\n');
for (const [name, rows] of Object.entries({ runs: runRows, jobs: jobRows, steps: stepRows, lighthouse: auditRows })) {
  await writeFile(join(output, name + '.csv'), csv(rows));
}
console.log(`Wrote ${runRows.length} attempts and ${auditRows.length} Lighthouse samples to ${output}`);
