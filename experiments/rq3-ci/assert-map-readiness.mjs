import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const directory = process.argv[2] ?? '.lighthouseci';
const thresholdMs = 9000;
const { samples } = JSON.parse(readFileSync(join(directory, 'summary.json'), 'utf8'));
const mapSamples = samples.filter(({ url }) => new URL(url).pathname === '/map');
const timings = mapSamples.map(({ map }) => map?.canvasVisibleMs);
const complete = timings.length === 3 && timings.every((time) => Number.isFinite(time) && time >= 0);
const medianMs = complete ? [...timings].sort((a, b) => a - b)[1] : null;
const outcome = !complete ? 'invalid' : medianMs > thresholdMs ? 'failure' : 'pass';
writeFileSync(join(directory, 'canvas-assertion.json'),
  JSON.stringify({ outcome, thresholdMs, medianMs, samplesMs: timings }, null, 2) + '\n');
console.log(`Map canvas readiness: ${outcome}, median ${medianMs ?? 'unavailable'} ms, limit ${thresholdMs} ms`);
process.exitCode = outcome === 'pass' ? 0 : outcome === 'failure' ? 1 : 2;
