import assert from 'node:assert/strict';

const origin = new URL(process.argv[2] ?? 'http://127.0.0.1:18080');
assert.equal(origin.protocol, 'http:', 'Use the local HTTP proxy');
assert.ok(['localhost', '127.0.0.1'].includes(origin.hostname), 'Use a loopback origin');

async function get(path) {
  const response = await fetch(new URL(path, origin), {
    redirect: 'error',
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status !== 200) {
    const body = await response.text();
    throw new Error(`GET ${path} returned ${response.status}: ${body.slice(0, 250)}`);
  }
  return response;
}

const home = await get('/');
assert.match(home.headers.get('content-type') ?? '', /^text\/html\b/);
assert.match(home.headers.get('cache-control') ?? '', /\bno-store\b/);
assert.match(await home.text(), /<h1\b[^>]*>\s*Colombia is yours to explore\.\s*<\/h1>/);
console.log('PASS SSR home heading in the raw HTML response');

const health = await (await get('/api/health')).json();
assert.equal(health.status, 'ok');
assert.equal(health.database, 'connected');
assert.match(health.postgis, /^3\.6(?:[.\s]|$)/);
console.log('PASS API health backed by PostGIS');

const viewport = '/api/poi?bbox=-74.10,4.64,-74.07,4.67';
const collection = await (await get(viewport)).json();
assert.equal(collection.type, 'FeatureCollection');
assert.deepEqual(collection.features.map(({ id }) => id), ['N/900001', 'N/900002']);
assert.deepEqual(collection.features[0].geometry, {
  type: 'Point',
  coordinates: [-74.08, 4.65],
});
const filtered = await (await get(`${viewport}&categories=museums_culture`)).json();
assert.deepEqual(filtered.features.map(({ id }) => id), ['N/900001']);
console.log('PASS spatial viewport and category filter');

const detail = await (await get('/api/poi/N/900001')).json();
assert.equal(detail.id, 'N/900001');
assert.equal(detail.name, 'RQ3 Museum');
assert.deepEqual(detail.coordinates, [-74.08, 4.65]);
assert.equal(detail.description, 'Synthetic RQ3 museum');
assert.equal(detail.address, 'Fixture Avenue 1, Bogota');
assert.equal(detail.wheelchair, 'yes');
console.log('PASS POI detail with metadata from osm_features');
