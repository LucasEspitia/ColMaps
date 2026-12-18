import type { CapacitorConfig } from '@capacitor/cli';

import { existsSync, readFileSync } from 'node:fs';

const webDir = 'dist/mobile/browser';
const target = webDir + '/api-target.json';
const emulator = existsSync(target) && JSON.parse(readFileSync(target, 'utf8')).emulator === true;

const config: CapacitorConfig = {
  appId: 'com.colmaps.app',
  appName: 'ColMaps',
  webDir,
  // Match the local HTTP API without allowing mixed content in the WebView.
  server: { androidScheme: emulator ? 'http' : 'https' },
};

export default config;
