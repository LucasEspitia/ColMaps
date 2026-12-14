import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { arch, platform, release } from 'node:os';
import { join } from 'node:path';
import { chromium } from '@playwright/test';
import config from './lighthouserc.cjs';

const require = createRequire(import.meta.url);
const { collect } = config.ci;
const output = '.lighthouseci';
const chromePath = chromium.executablePath();
if (!existsSync(chromePath)) {
  throw new Error('Install full Chromium with: npx playwright install chromium');
}

for (const [index, url] of collect.url.entries()) {
  const response = await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(10_000) });
  const title = ['Home | ColMaps', 'About | ColMaps'][index];
  if (!response.ok || !response.headers.get('content-type')?.includes('text/html') ||
      !(await response.text()).includes(`<title>${title}</title>`)) {
    throw new Error(`Expected SSR page "${title}" at ${url}; HTTP ${response.status}`);
  }
  console.log(`Verified SSR route: ${url} (${response.status})`);
}

const startedAt = new Date().toISOString();
const start = performance.now();
const result = spawnSync(process.execPath, [
  require.resolve('@lhci/cli/src/cli.js'), 'collect', '--config=lighthouserc.cjs',
], { stdio: 'inherit', env: { ...process.env, CHROME_PATH: chromePath } });
const durationMs = Math.round(performance.now() - start);

mkdirSync(output, { recursive: true });
const auditIds = [
  'first-contentful-paint', 'largest-contentful-paint', 'speed-index',
  'total-blocking-time', 'cumulative-layout-shift',
];
const samples = readdirSync(output)
  .filter((file) => /^lhr-.*\.json$/.test(file))
  .sort()
  .map((json) => {
    const report = JSON.parse(readFileSync(join(output, json), 'utf8'));
    const html = json.replace(/\.json$/, '.html');
    return {
      json,
      html: existsSync(join(output, html)) ? html : null,
      url: report.requestedUrl,
      finalUrl: report.finalDisplayedUrl,
      fetchTime: report.fetchTime,
      durationMs: report.timing.total,
      lighthouseVersion: report.lighthouseVersion,
      browser: report.environment.hostUserAgent,
      runtimeError: report.runtimeError ?? null,
      categories: Object.fromEntries(
        Object.entries(report.categories).map(([category, value]) => [category, value.score]),
      ),
      labMetrics: Object.fromEntries(auditIds.map((id) => {
        const { numericValue, numericUnit } = report.audits[id] ?? {};
        return [id, { value: numericValue ?? null, unit: numericUnit ?? null }];
      })),
    };
  });
const summary = {
  startedAt,
  durationMs,
  collectionExitCode: result.status,
  node: process.version,
  host: { platform: platform(), release: release(), arch: arch() },
  github: {
    sha: process.env.GITHUB_SHA ?? null,
    runId: process.env.GITHUB_RUN_ID ?? null,
    runAttempt: process.env.GITHUB_RUN_ATTEMPT ?? null,
    runnerImage: process.env.ImageVersion ?? null,
  },
  settings: collect.settings,
  samples,
};
writeFileSync(join(output, 'summary.json'), JSON.stringify(summary, null, 2) + '\n');
console.log(`Saved ${samples.length} Lighthouse samples in ${(durationMs / 1000).toFixed(1)} s`);

if (result.error) throw result.error;
if (result.status !== 0) process.exit(result.status ?? 1);
for (const url of collect.url) {
  const reports = samples.filter((sample) => sample.url === url);
  if (reports.length !== collect.numberOfRuns || reports.some((sample) =>
    !sample.html || sample.finalUrl !== url || sample.runtimeError ||
    collect.settings.onlyCategories.some((category) => !Number.isFinite(sample.categories[category])),
  )) {
    throw new Error(`Missing or invalid Lighthouse reports for ${url}`);
  }
}
