import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { arch, platform, release } from 'node:os';
import { join } from 'node:path';
import { chromium } from '@playwright/test';
import config from './lighthouserc.cjs';
import { basemapFixtureUrl } from './basemap-fixture.mjs';

const require = createRequire(import.meta.url);
const { collect } = config.ci;
const output = '.lighthouseci';
const chromePath = chromium.executablePath();
if (!existsSync(chromePath)) {
  throw new Error('Install full Chromium with: npx playwright install chromium');
}

for (const url of collect.url) {
  const response = await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(10_000) });
  const title = (new URL(url).pathname === '/map' ? 'Map' : 'Home') + ' | ColMaps';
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
function mapEvidence(report) {
  const origin = new URL(report.requestedUrl).origin;
  const requests = report.audits['network-requests']?.details?.items ?? [];
  const localRequest = (path, query) => requests.find((request) => {
    const url = new URL(request.url);
    return url.origin === origin && url.pathname === path && request.statusCode === 200 &&
      (!query || url.searchParams.has(query));
  });
  const viewport = localRequest('/api/poi', 'bbox');
  return {
    canvasVisibleMs: report.audits['user-timings']?.details?.items
      ?.find((item) => item.name === 'rq3:map-canvas-visible')?.startTime ?? null,
    fixtureStyle: requests.some((request) =>
      request.url === basemapFixtureUrl && request.statusCode === 200,
    ),
    workerLoaded: Boolean(localRequest('/maplibre/maplibre-gl-worker.mjs')),
    boundaryLoaded: Boolean(localRequest('/map/colombia-region.geojson')),
    viewportUrl: viewport?.url ?? null,
    viewportBytes: viewport?.resourceSize ?? null,
    externalRequests: requests.map((request) => request.url).filter((url) =>
      /^https?:/.test(url) && new URL(url).origin !== origin && url !== basemapFixtureUrl,
    ),
  };
}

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
      map: new URL(report.requestedUrl).pathname === '/map' ? mapEvidence(report) : null,
      categories: Object.fromEntries(
        Object.entries(report.categories).map(([category, value]) => [category, value.score]),
      ),
      labMetrics: Object.fromEntries(auditIds.map((id) => {
        const { numericValue, numericUnit } = report.audits[id] ?? {};
        return [id, { value: numericValue ?? null, unit: numericUnit ?? null }];
      })),
    };
  });
// Replay the exact reported viewport after collection to verify the data size
// without adding any traffic to the Lighthouse measurement window.
for (const { map } of samples) {
  if (!map?.viewportUrl) continue;
  try {
    const response = await fetch(map.viewportUrl, { redirect: 'error', signal: AbortSignal.timeout(10_000) });
    const data = response.ok ? await response.json() : null;
    map.fixturePoiCount = data?.type === 'FeatureCollection' ? data.features.length : null;
  } catch (error) {
    map.fixtureProbeError = error.message;
  }
}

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
  browserLaunchArgs: collect.puppeteerLaunchOptions.args,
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
for (const { url, map } of samples) {
  if (new URL(url).pathname !== '/map') continue;
  if (!map || !Number.isFinite(map.canvasVisibleMs) || !map.fixtureStyle ||
      !map.workerLoaded || !map.boundaryLoaded || !map.viewportUrl ||
      map.fixturePoiCount !== 99 || map.externalRequests.length) {
    throw new Error(`Incomplete or non-isolated map navigation: ${JSON.stringify(map)}`);
  }
  console.log(`Verified map canvas at ${Math.round(map.canvasVisibleMs)} ms, local boundaries and viewport with ${map.fixturePoiCount} fixture POIs`);
}
