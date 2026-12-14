const origin = new URL(process.env.RQ3_BASE_URL ?? 'http://127.0.0.1:18080');
if (origin.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(origin.hostname)) {
  throw new Error('RQ3 Lighthouse CI requires the isolated loopback HTTP stack.');
}

module.exports = {
  ci: {
    collect: {
      url: [new URL('/', origin).href, new URL('/about', origin).href],
      numberOfRuns: 3,
      settings: {
        preset: 'desktop',
        chromeFlags: '--no-sandbox',
        screenEmulation: { mobile: false, width: 1280, height: 900, deviceScaleRatio: 1, disabled: false },
        throttlingMethod: 'simulate',
        throttling: { rttMs: 40, throughputKbps: 10240, cpuSlowdownMultiplier: 1 },
        locale: 'en-US',
        onlyCategories: ['performance', 'accessibility', 'best-practices', 'seo'],
      },
    },
    assert: {
      assertions: {
        'categories:performance': ['warn', { minScore: 0.85, aggregationMethod: 'median' }],
        'categories:accessibility': ['error', { minScore: 0.90, aggregationMethod: 'median' }],
        'categories:best-practices': ['error', { minScore: 0.95, aggregationMethod: 'median' }],
        'categories:seo': ['error', { minScore: 0.75, aggregationMethod: 'median' }],
      },
    },
  },
};
