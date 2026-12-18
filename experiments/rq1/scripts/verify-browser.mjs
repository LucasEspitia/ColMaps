// Run from the repository root. No changes to the Angular or NestJS servers.
import { createRequire } from "node:module";
import { strict as assert } from "node:assert";
import { writeFileSync } from "node:fs";
const require = createRequire(
  new URL("../../../frontend/package.json", import.meta.url),
);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");
const express = require("express");
const app = express();
app.use(express.static("frontend/dist/mobile/browser"));
app.use((req, res) =>
  res.sendFile("index.html", { root: "frontend/dist/mobile/browser" }),
);
const server = app.listen(4273, "127.0.0.1");
const browser = await chromium.launch({ channel: "chrome" });
const results = { chrome: browser.version(), cases: [] };
async function run(name, test) {
  try {
    const evidence = await test();
    results.cases.push({ name, status: "PASS", evidence });
    console.log(name, "PASS");
  } catch (error) {
    results.cases.push({
      name,
      status: "FAIL",
      error: error.message.split("\n")[0],
    });
    console.error(name, error.message.slice(0, 230));
    process.exitCode = 1;
  }
}
const base = "http://localhost:4272";
const mobile = "http://127.0.0.1:4273";
const api = "http://localhost:3000";
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function session(large = false) {
  const p = await browser.newPage({
    viewport: { width: 360, height: 800 },
    hasTouch: true,
    isMobile: true,
  });
  p.setDefaultTimeout(15000);
  if (large)
    await p
      .context()
      .addCookies([
        {
          url: base,
          name: "colmaps_accessibility_v1",
          value: encodeURIComponent(
            JSON.stringify({
              textScale: 130,
              textSpacing: "increased",
              highContrast: true,
              reducedMotion: false,
              underlineLinks: false,
              colorVisionMode: "default",
            }),
          ),
        },
      ]);
  // Test-only reverse proxy. Forward real API responses to the same-origin web client.
  await p.route(base + "/api/**", async (r) =>
    r.fulfill({
      response: await p.request.get(r.request().url().replace(base, api)),
    }),
  );
  return p;
}
const go = async (p, path) => {
  const res = await p.goto(path, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  assert.equal(res.status(), 200);
  await p.locator("main > :nth-child(2)").waitFor({ state: "attached" });
  await wait(650);
  return (await res.text()).includes("ngh=");
};
async function fit(el) {
  await el.waitFor();
  const b = await el.boundingBox(),
    size = el.page().viewportSize();
  assert(
    b.x >= -1 &&
      b.y >= -1 &&
      b.x + b.width <= size.width + 1 &&
      b.y + b.height <= size.height + 1,
    JSON.stringify(b),
  );
}
try {
  await run("Packaged browser files without SSR", async () => {
    const p = await session();
    assert.equal(await go(p, mobile + "/"), false);
    await p.locator("app-home").waitFor();
    await p.locator('[aria-label="Open navigation menu"]').tap();
    await p.locator('tui-drawer a[href="/map"]').tap();
    await p.locator("canvas").waitFor({ timeout: 45000 });
    await p.locator(".category-rail button").first().tap();
    await p.waitForURL(/categories=attractions/);
    await p.close();
    return "Static startup, menu, canvas, query parameters. No assertion on API results.";
  });
  for (const large of [false, true]) {
    const p = await session(large);
    const mode = large ? "enlarged" : "default";
    for (const path of ["/", "/about", "/search", "/quality", "/map"])
      await run("SSR " + mode + " " + path, async () => {
        assert(await go(p, base + path), "SSR markers absent");
        if (path === "/quality") await p.locator("#overview-title").waitFor();
        if (path === "/search")
          await p
            .locator('[aria-label="Point of interest categories"] button')
            .first()
            .tap();
        if (path === "/map")
          await p.locator("canvas").waitFor({ timeout: 45000 });
        const widths = [];
        for (const [width, height] of [
          [360, 800],
          [390, 844],
          [430, 932],
          [768, 1024],
          [1024, 768],
          [1440, 900],
          [800, 360],
        ]) {
          await p.setViewportSize({ width, height });
          await wait(280);
          const doc = await p.evaluate(
            () => document.documentElement.scrollWidth,
          );
          assert.equal(doc, width, path + " " + width + " overflow " + doc);
          if (path === "/map") {
            await fit(p.locator("canvas"));
            await fit(p.locator("app-navbar button:visible").first());
            if (width === 800) {
              await p.locator("app-map-toolbar button").first().tap();
              const done = p.locator("dialog footer button");
              await fit(done);
              const options = p.locator("dialog [aria-pressed]");
              await options.first().tap();
              await options.last().tap();
              await done.tap();
            }
          }
          if (path === "/search")
            assert(
              await p
                .locator('[aria-label="Point of interest categories"] button')
                .evaluateAll((a) =>
                  a.every((e) => e.scrollWidth <= e.clientWidth + 1),
                ),
            );
          if (path === "/about")
            for (const s of ["#about-title", 'a[href^="mailto"]'])
              assert(
                await p
                  .locator(s)
                  .evaluate((e) => e.scrollWidth <= e.clientWidth + 1),
              );
          widths.push(doc);
        }
        await p.setViewportSize({ width: 360, height: 800 });
        await wait(500);
        if (path === "/") {
          await p.locator('[aria-label="Open navigation menu"]').tap();
          await p
            .locator('tui-drawer [aria-label="Open accessibility settings"]')
            .tap();
          await wait(600);
          const close = p.locator("#accessibility-close");
          await fit(close);
          await fit(p.locator("#accessibility-title"));
          assert.equal(
            await p.locator("#accessibility-high-contrast").isChecked(),
            large,
          );
          await close.tap();
        }
        return widths;
      });
    await p.close();
  }
  const p = await session();
  const viewport = () =>
    p.waitForResponse(
      (r) => r.url().includes("/api/poi?") && r.status() === 200,
      { timeout: 45000 },
    );
  await run("Live PostGIS viewport, marker and detail", async () => {
    const response = viewport();
    await go(p, base + "/map");
    const data = await response;
    const points = (await data.json()).features;
    await p.locator("canvas").waitFor({ timeout: 45000 });
    await wait(2200);
    const box = await p.locator("canvas").boundingBox();
    const [w, s, e, n] = new URL(data.url()).searchParams
      .get("bbox")
      .split(",")
      .map(Number);
    const y = (lat) => Math.asinh(Math.tan((lat * Math.PI) / 180));
    const [x0, y0] = points
      .map((f) => f.geometry.coordinates)
      .map(([lng, lat]) => [
        (box.width * (lng - w)) / (e - w),
        (box.height * (y(n) - y(lat))) / (y(n) - y(s)),
      ])
      .find(([a, b]) => a > 35 && a < 280 && b > 230 && b < box.height - 110);
    const detail = p.waitForResponse((r) => r.url().includes("/api/poi/"));
    await p.touchscreen.tap(box.x + x0, box.y + y0);
    assert.equal((await detail).status(), 200);
    await p.getByText("View details", { exact: true }).tap();
    await p.locator("app-poi-preview tui-scrollbar").waitFor();
    await p.locator('[aria-label="Close place details"]').tap();
    await p.locator(".maplibregl-ctrl-attrib").waitFor();
    return points.length;
  });
  await run("Touch pan and filter refresh", async () => {
    const session = await p.context().newCDPSession(p);
    const moved = viewport();
    for (const y of [520, 495, 470, 440, 410, 380, 350, 0])
      await session.send("Input.dispatchTouchEvent", {
        type: y === 520 ? "touchStart" : y ? "touchMove" : "touchEnd",
        touchPoints: y ? [{ x: 150, y }] : [],
      });
    await moved;
    await wait(800);
    const filtered = viewport();
    await p.locator(".category-rail button").first().tap();
    const res = await filtered;
    assert(res.url().includes("categories=attractions"));
    return (await res.json()).features.length;
  });
  await run("Injected 429 and real retry", async () => {
    await p.route(
      base + "/api/poi?**",
      (r) => r.fulfill({ status: 429, json: {} }),
      { times: 1 },
    );
    await p.locator(".category-rail button").first().tap();
    const button = p.getByText("Retry loading points");
    await button.waitFor();
    const recovered = viewport();
    await button.tap();
    await recovered;
    await button.waitFor({ state: "hidden" });
  });
} finally {
  await browser.close();
  server.close();
  writeFileSync(
    new URL("../results/browser-results.json", import.meta.url),
    JSON.stringify(results, null, 2) + "\n",
  );
}
