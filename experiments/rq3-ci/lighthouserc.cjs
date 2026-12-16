const origin = new URL(process.env.RQ3_BASE_URL ?? 'http://127.0.0.1:18080');
if (origin.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(origin.hostname)) {
  throw new Error('RQ3 Lighthouse CI requires the isolated loopback HTTP stack.');
}

module.exports = {
  ci: {
    collect: {
      url: [new URL('/map', origin).href, ...(process.env.RQ3_LIGHTHOUSE_HOME === '1' ? [origin.origin + '/'] : [])],
      puppeteerScript: './lighthouse-browser.cjs',
      puppeteerLaunchOptions: {
        args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
      },
      numberOfRuns: 3,
      settings: {
        preset: 'desktop',
        screenEmulation: { mobile: false, width: 1280, height: 900, deviceScaleRatio: 1, disabled: false },
        throttlingMethod: 'simulate',
        throttling: { rttMs: 40, throughputKbps: 10240, cpuSlowdownMultiplier: 1 },
        // Keep recording past the boundary download until the canvas can render.
        pauseAfterLoadMs: 25000,
        locale: 'en-US',
        onlyCategories: ['performance', 'accessibility', 'best-practices', 'seo'],
      },
    },
    assert: {
      assertions: {
        'aria-hidden-focus': ['error', { minScore: 1, aggregationMethod: 'median' }],
        'categories:performance': ['warn', { minScore: 0.30, aggregationMethod: 'median' }],
        'categories:accessibility': ['error', { minScore: 0.95, aggregationMethod: 'median' }],
        'categories:best-practices': ['error', { minScore: 0.95, aggregationMethod: 'median' }],
        'categories:seo': ['error', { minScore: 0.75, aggregationMethod: 'median' }],
      },
    },
  },
};
