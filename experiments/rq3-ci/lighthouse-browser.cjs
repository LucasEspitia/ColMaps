const { chromium } = require('@playwright/test');

let configured = false;

module.exports = async (browser, { url }) => {
  if (configured) return;
  const { basemapFixtureUrl, basemapFixtureResponse } = await import('./basemap-fixture.mjs');
  const origin = new URL(url).origin;
  const connection = await chromium.connectOverCDP(browser.wsEndpoint());
  const [context] = connection.contexts();

  // Configure the browser context before Lighthouse opens its audit tabs.
  await context.route('**/*', (route) => {
    const requestUrl = route.request().url();
    if (requestUrl === basemapFixtureUrl) return route.fulfill(basemapFixtureResponse);
    if (new URL(requestUrl).origin === origin) return route.continue();
    return route.abort('blockedbyclient');
  });

  // Record map visibility inside the navigation trace without delaying the audit.
  await context.addInitScript(() => {
    if (location.pathname !== '/map') return;
    document.addEventListener('DOMContentLoaded', () => {
      const map = document.querySelector('app-map-canvas');
      if (!map) return;
      const markVisible = () => {
        const canvas = map.querySelector('canvas.maplibregl-canvas');
        if (!canvas?.width || !canvas.height || getComputedStyle(canvas).visibility !== 'visible') return;
        performance.mark('rq3:map-canvas-visible');
        observer.disconnect();
      };
      const observer = new MutationObserver(markVisible);
      observer.observe(map, {
        childList: true, subtree: true, attributes: true, attributeFilter: ['class'],
      });
      markVisible();
    }, { once: true });
  });

  configured = true;
};
