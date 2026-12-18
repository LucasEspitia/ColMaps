import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const { CAPACITOR_WEB_DIR, CAPACITOR_PLATFORM_NAME } = process.env;
const target = JSON.parse(readFileSync(join(CAPACITOR_WEB_DIR, 'api-target.json'), 'utf8'));
if (target.emulator && CAPACITOR_PLATFORM_NAME !== 'android') {
  throw new Error('Android emulator assets cannot be copied to this platform. Run npm run build:mobile first.');
}
