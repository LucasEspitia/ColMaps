import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';

const emulator = process.argv.includes('--emulator');
const configuration = emulator ? 'mobile,emulator' : 'mobile';
const args = ['build', '--configuration', configuration];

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

const { environment } = await import(
  emulator ? '../src/environments/environment.mobile-dev.ts' : '../src/environments/environment.mobile.ts'
);
const output = 'dist/mobile/browser';
const index = output + '/index.html';
writeFileSync(index, readFileSync(index, 'utf8').replace('initial-scale=1"', 'initial-scale=1, viewport-fit=cover"'));
const bundled = readdirSync(output).some(
  file => file.endsWith('.js') && readFileSync(output + '/' + file, 'utf8').includes(environment.apiUrl),
);
if (!bundled) throw new Error('Expected API missing from mobile bundle');

// This file travels with the web assets, including through a separate cap sync.
writeFileSync(
  'dist/mobile/browser/api-target.json',
  JSON.stringify({ apiUrl: environment.apiUrl, emulator }) + '\n',
);
console.log('Mobile API:', environment.apiUrl);
