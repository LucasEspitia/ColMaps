import { expect, test } from '@playwright/test';

const museumId = 'N/900001';
const cafeId = 'N/900002';
const outsideMuseumId = 'N/900003';
const category = 'museums_culture';

test('renders the home page on the server and navigates to discovery', async ({ page }) => {
  const home = await page.goto('/');
  expect(home.status()).toBe(200);
  expect(home.headers()['cache-control']).toContain('no-store');
  expect(await home.text()).toMatch(/<h1\b[^>]*>\s*Colombia is yours to explore\.\s*<\/h1>/);

  const hero = page.getByRole('region', { name: 'Colombia is yours to explore.' });
  await hero.getByRole('link', { name: 'Try It', exact: true }).click();
  await expect(page).toHaveURL(/\/search$/);
  await expect(page.getByRole('heading', { name: /Discover Colombia.*Your way/ })).toBeVisible();
});

function viewportResponse(page, categories, matchesBounds = () => true) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.origin === new URL(page.url()).origin &&
      url.pathname === '/api/poi' &&
      url.searchParams.has('bbox') &&
      url.searchParams.get('categories') === categories &&
      matchesBounds(url.searchParams.get('bbox').split(',').map(Number))
    );
  });
}

async function readViewport(response) {
  expect(response.status()).toBe(200);
  const collection = await response.json();
  expect(collection.type).toBe('FeatureCollection');
  return collection.features;
}

function markerPosition(box, bbox, coordinates) {
  const [west, south, east, north] = bbox.split(',').map(Number);
  const [longitude, latitude] = coordinates;
  const mercatorY = (degrees) => Math.asinh(Math.tan((degrees * Math.PI) / 180));
  // The initial camera is north-up and unpitched. Use the bounds the map
  // itself sent to the API to locate the rendered point in CSS pixels.
  return {
    x: box.x + (box.width * (longitude - west)) / (east - west),
    y: box.y + (box.height * (mercatorY(north) - mercatorY(latitude))) /
      (mercatorY(north) - mercatorY(south)),
  };
}

test('loads the map, filters real viewport results, and opens a rendered POI', async ({
  page,
  context,
  baseURL,
}) => {
  test.setTimeout(60_000);
  // Match the browser's reduced-motion setting in the app so the island check
  // exercises the final viewport without depending on a WebGL camera animation.
  await context.addCookies([{
    name: 'colmaps_accessibility_v1',
    value: encodeURIComponent(JSON.stringify({ reducedMotion: true })),
    url: baseURL,
  }]);
  await page.route('https://tiles.openfreemap.org/styles/liberty', (route) =>
    route.fulfill({
      headers: { 'access-control-allow-origin': '*' },
      json: {
        version: 8,
        sources: {},
        layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#e0eef2' } }],
      },
    }),
  );

  const initial = viewportResponse(page, null);
  await page.goto('/map');
  const map = page.getByRole('region', { name: 'Explore places in Colombia' });
  const canvas = map.locator('canvas.maplibregl-canvas');
  // The app allows 30 seconds for the real boundary mask to render in WebGL.
  await expect(canvas).toBeVisible({ timeout: 30_000 });
  await expect(map.getByRole('status', { name: 'Loading map' })).toBeHidden();
  expect((await readViewport(await initial)).map(({ id }) => id)).toEqual([
    museumId, cafeId, outsideMuseumId,
  ]);

  const filter = map.getByRole('button', { name: /Categories: filter points of interest/ });
  await filter.click();
  const filtered = viewportResponse(page, category);
  await map.getByRole('button', { name: 'Museums & Culture', exact: true }).click();
  await expect(page).toHaveURL(/\?categories=museums_culture$/);
  await filter.press('Escape');
  await expect(map.getByRole('region', { name: 'Explore by category' })).toBeHidden();

  const response = await filtered;
  const features = await readViewport(response);
  expect(features.map(({ id }) => id)).toEqual([museumId, outsideMuseumId]);
  const bbox = new URL(response.url()).searchParams.get('bbox');
  const { x, y } = markerPosition(await canvas.boundingBox(), bbox, features[0].geometry.coordinates);

  const preview = map.getByRole('article', { name: 'Selected point of interest' });
  const detailResponse = page.waitForResponse((result) =>
    new URL(result.url()).pathname === `/api/poi/${museumId}`,
  );
  // The response arrives before MapLibre's worker updates the rendered POI layer.
  await expect.poll(async () => {
    if (await preview.isVisible()) return true;
    await page.mouse.click(x, y);
    return preview.isVisible();
  }).toBe(true);
  expect((await detailResponse).status()).toBe(200);
  await expect(preview.getByRole('heading', { name: 'RQ3 Museum' })).toBeVisible();
  await expect(preview.getByText('Synthetic RQ3 museum', { exact: true })).toBeVisible();
  await expect(preview.getByText('Fixture Avenue 1, Bogota', { exact: true })).toBeVisible();
  await preview.getByRole('button', { name: 'Close place details' }).click();
  await expect(preview).toBeHidden();

  const islands = viewportResponse(page, category, ([, south, east]) => east < -79 && south > 10);
  await map.getByRole('button', { name: 'Explore the islands' }).click();
  expect(await readViewport(await islands)).toEqual([]);
  await expect(map.getByRole('button', { name: 'Back to Colombia' })).toBeVisible();
});
