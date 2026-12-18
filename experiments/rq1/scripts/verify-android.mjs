// Debug emulator only. Routes only public POI GET requests through a local NestJS test transport.
import { strict as assert } from "node:assert";
import { writeFileSync } from "node:fs";
const target = (
  await (await fetch("http://127.0.0.1:9228/json/list")).json()
).find((t) => t.url.startsWith("https://localhost/"));
if (!target) throw Error("no app");
let ws = new WebSocket(target.webSocketDebuggerUrl);
let i = 0,
  requests = new Map();
ws.onmessage = (e) => {
  let { id, result, error, method, params } = JSON.parse(e.data);
  if (id) {
    requests.get(id)(error || result);
    requests.delete(id);
  }
  if (method === "Fetch.requestPaused")
    relay(params).catch((e) => console.error(e.message));
  if (method === "Network.loadingFailed")
    console.log(params.errorText, params.corsErrorStatus);
  if (method === "Runtime.exceptionThrown")
    console.log(
      "exception",
      params.exceptionDetails.exception?.description.slice(0, 180),
    );
  if (
    method === "Log.entryAdded" &&
    params.entry.level === "error" &&
    !params.entry.url?.includes("favicon")
  )
    console.log(
      params.entry.url?.slice(0, 92),
      params.entry.text.slice(0, 155),
    );
};
await new Promise((resolve) => (ws.onopen = resolve));
const send = (method, params = {}) =>
  new Promise((resolve) => {
    requests.set(++i, resolve);
    ws.send(JSON.stringify({ method, params, id: i }));
  });
const wait = (t) => new Promise((r) => setTimeout(r, t));
await send("Runtime.enable");
await send("Network.enable");
const tap = async (sel) => {
  let r = await send("Runtime.evaluate", {
    expression:
      "(()=>{let e=Array.from(document.querySelectorAll(" +
      JSON.stringify(sel) +
      ")).find(x=>x.offsetWidth);if(!e)return null;e.scrollIntoView({block:'nearest'});let a=e.getBoundingClientRect();return {x:a.x+a.width/2,y:a.y+a.height/2}})()",
    returnByValue: true,
  });
  if (!r.result.value) throw Error(sel);
  await wait(270);
  await send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [r.result.value],
  });
  await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await wait(1300);
};
let events = [],
  failure = false;
async function relay({ requestId, request }) {
  const url = new URL(request.url);
  if (
    url.origin !== "https://colmaps.com" ||
    !/^\/api\/poi(\/([NWR])\/\d+)?$/.test(url.pathname) ||
    request.method !== "GET"
  ) {
    await send("Fetch.continueRequest", { requestId });
    return;
  }
  const response = await fetch(
    "http://localhost:3000" + url.pathname + url.search,
  );
  const data = await response.json();
  const code = failure ? 429 : response.status;
  failure = false;
  await send("Fetch.fulfillRequest", {
    requestId,
    responseCode: code,
    responseHeaders: [
      { name: "Content-Type", value: "application/json" },
      { name: "Access-Control-Allow-Origin", value: "https://localhost" },
    ],
    body: Buffer.from(JSON.stringify(code === 429 ? {} : data)).toString(
      "base64",
    ),
  });
  events.push({ url, data, code });
}
const evaluate = async (f) =>
  (
    await send("Runtime.evaluate", {
      expression: "(" + f + ")()",
      returnByValue: true,
    })
  ).result.value;
async function gesture(start, end) {
  for (let i = 0; i <= 9; i++) {
    const touchPoints = start.map(([x, y], j) => ({
      x: x + ((end[j][0] - x) * i) / 9,
      y: y + ((end[j][1] - y) * i) / 9,
      id: j + 1,
    }));
    await send("Input.dispatchTouchEvent", {
      type: i ? "touchMove" : "touchStart",
      touchPoints,
    });
    await wait(90);
  }
  await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await wait(3000);
}
const test = async (name, fn) => {
  const before = events.length;
  await fn();
  for (let i = 0; i < 30 && events.length === before; i++) await wait(400);
  assert(events.length > before, name);
  console.log(name, events.at(-1).code, events.at(-1).url.search);
};
try {
  const enabled = await send("Fetch.enable", {
    patterns: [{ urlPattern: "https://colmaps.com/api/poi*" }],
  });
  assert(!enabled.message, enabled.message);
  const canvas = await evaluate(() =>
    document.querySelector("canvas").getBoundingClientRect().toJSON(),
  );
  assert(canvas.width > 320 && canvas.width < 500 && canvas.height > 550);
  if (!(await evaluate(() => location.search.includes("categories=attractions")))) {
    await test("select attractions", () => tap(".category-rail button"));
    assert.equal(events.at(-1).url.searchParams.get("categories"), "attractions");
  }
  await test("clear attractions", () => tap(".category-rail button"));
  assert(!events.at(-1).url.searchParams.has("categories"));
  await wait(3000);
  const { url, data } = events.at(-1);
  const [w, s, e, n] = url.searchParams.get("bbox").split(",").map(Number);
  const y = (lat) => Math.asinh(Math.tan((lat * Math.PI) / 180));
  const pt = data.features
    .map((f) => f.geometry.coordinates)
    .map(([lng, lat]) => [
      (canvas.width * (lng - w)) / (e - w),
      (canvas.height * (y(n) - y(lat))) / (y(n) - y(s)) + canvas.top,
    ])
    .find(([a, b]) => a > 45 && a < 285 && b > 290 && b < 580);
  assert(pt, "No POI in the test area");
  await test("marker", async () => {
    await send("Input.dispatchTouchEvent", {type:"touchStart", touchPoints:[{x:pt[0],y:pt[1]}]});
    await send("Input.dispatchTouchEvent", {type:"touchEnd", touchPoints:[]});
  });
  assert.equal(events.at(-1).code, 200);
  assert.match(events.at(-1).url.pathname, /^\/api\/poi\/[NWR]\/\d+$/);
  await wait(1500);
  await tap("app-poi-preview button[tuiButton]");
  console.log(
    "preview",
    await evaluate(
      () => document.querySelector("app-poi-preview h2").innerText,
    ),
  );
  await tap('[aria-label="Close place details"]');
  await test("pan", () => gesture([[180, 460]], [[225, 405]]));
  await test("pinch", () =>
    gesture(
      [
        [155, 410],
        [225, 410],
      ],
      [
        [70, 410],
        [310, 410],
      ],
    ));
  await test("rotate", () =>
    gesture(
      [
        [85, 410],
        [295, 410],
      ],
      [
        [115, 340],
        [265, 480],
      ],
    ));
  failure = true;
  await test("injected rate limit", () => tap(".category-rail button"));
  await wait(1800);
  await test("retry", () => tap("app-map-canvas button"));
  assert.equal(events.at(-1).code, 200);
  writeFileSync(
    new URL("../results/android-relay-results.json", import.meta.url),
    JSON.stringify(
      events.map(({ url, code, data }) => ({
        path: url.pathname + url.search,
        code,
        features: code === 200 ? data.features?.length : undefined,
      })),
      null,
      2,
    ) + "\n",
  );
} finally {
  await send("Fetch.disable");
  ws.close();
}
