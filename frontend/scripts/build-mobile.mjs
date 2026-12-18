import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';

const args = ['build', '--configuration', 'mobile'];
const value = process.env.COLMAPS_API_URL;
if (value !== undefined) {
  const api = new URL(value);
  if (api.protocol !== 'https:' || api.username || api.password || /[?#]/.test(value)) {
    throw new Error('COLMAPS_API_URL must be HTTPS without credentials, query or fragment');
  }
  args.push('--define=COLMAPS_API_URL=' + JSON.stringify(api.href.replace(/\/+$/, '')));
}
execFileSync(process.execPath, ['node_modules/@angular/cli/bin/ng.js', ...args], {
  stdio: 'inherit',
});

for (const file of [
  'index.html',
  'maplibre/maplibre-gl-worker.mjs',
  'maplibre/maplibre-gl-shared.mjs',
]) {
  if (!existsSync('dist/mobile/browser/' + file)) throw new Error('Missing mobile asset ' + file);
}
if (existsSync('dist/mobile/server')) throw new Error('Unexpected mobile SSR output');
