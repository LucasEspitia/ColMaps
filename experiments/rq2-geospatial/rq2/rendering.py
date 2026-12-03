"""Measure the actual Angular POI path in a headed Playwright Chromium session."""

import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urlsplit

from .config import HERE, PORTS, REGIONS, ROOT
from .http import api_instances
from .runner import pair_order, save

ORIGIN = "http://127.0.0.1:4310"
DIMENSIONS = {"width": 1440, "height": 900}
COUNTS = (50, 100, 200)
EMPTY = b'{"type":"FeatureCollection","features":[]}'
HOOK = """
() => {
  const host = document.querySelector('app-map-canvas');
  const map = window.ng.getComponent(host).map;
  const source = map.getSource('pois');
  if (map.getLayer('poi-points').type !== 'circle' || map.getStyle().sources.pois.cluster)
    throw Error('Unexpected POI rendering path');
  const apply = source.setData.bind(source);
  let pending = null;
  const ids = rows => [...new Set(rows)].sort();
  source.setData = data => {
    const submitted = performance.now();
    const job = pending;
    const applied = apply(data);
    if (!job) return applied;
    pending = null;
    applied.then(() => {
      const acknowledged = performance.now();
      const listener = () => {
        const frame = performance.now();
        if (!map.isSourceLoaded('pois')) return;
        const rendered = ids(map.queryRenderedFeatures({layers:['poi-points']})
          .map(feature => feature.properties.poiId));
        if (JSON.stringify(rendered) !== JSON.stringify(job.ids)) return;
        map.off('render', listener);
        clearTimeout(job.timeout);
        const requests = performance.getEntriesByType('resource')
          .filter(entry => new URL(entry.name).pathname === '/api/poi');
        const request = requests.at(-1);
        job.resolve({
          browser_http_ms: request ? request.responseEnd - request.startTime : null,
          post_response_to_source_ms: request && submitted >= request.responseEnd ? submitted - request.responseEnd : null,
          source_ack_ms: acknowledged - submitted,
          render_ms: frame - submitted,
          end_to_end_ms: frame - job.start,
          submitted_ids: data.features.map(feature => feature.properties.poiId),
          submitted_features: data.features,
          rendered_ids: rendered
        });
      };
      job.timeout = setTimeout(() => {
        map.off('render', listener);
        const seen = ids(map.queryRenderedFeatures({layers:['poi-points']}).map(f => f.properties.poiId));
        job.reject(Error('POI frame mismatch, expected=' + job.ids.length + ', rendered=' + seen.length +
          ', missing=' + job.ids.filter(id => !seen.includes(id)).slice(0,8)));
      }, 12000);
      map.on('render', listener);
      map.triggerRepaint();
    }, job.reject);
    return applied;
  };
  window.rq2Map = {
    camera: bounds => {
      const c = map.cameraForBounds(bounds, {padding: 32, bearing: 0});
      return {center: [c.center.lng,c.center.lat], zoom: c.zoom, bearing: 0, pitch: 0};
    },
    ready: () => map.loaded() && !map.isMoving(),
    configuration: () => {
      const gl = map.painter.context.gl;
      const debug = gl.getExtension('WEBGL_debug_renderer_info');
      return {gpu: gl.getParameter(debug ? debug.UNMASKED_RENDERER_WEBGL : gl.RENDERER), canvas:[map.getCanvas().clientWidth,map.getCanvas().clientHeight],
        categories: window.ng.getComponent(host).categories(), style: map.getStyle().name};
    },
    move: ({camera, expected}) => new Promise((resolve,reject) => {
      if (pending) throw Error('Concurrent POI update');
      performance.clearResourceTimings();
      pending = {ids:ids(expected), resolve,reject,start:performance.now()};
      const job = pending;
      setTimeout(() => {
        if (pending === job) {
          pending = null;
          reject(Error('Viewport move did not submit POIs'));
        }
      }, 12000);
      map.jumpTo(camera);
    })
  };
}
"""


def canonical(collection):
    return json.dumps(collection, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def experiment(args, directory, manifest, rows):
    from playwright.sync_api import sync_playwright

    manifest["api_instances"] = api_instances()
    manifest["software"]["playwright"] = version("playwright")
    manifest["software"]["angular"] = json.loads((ROOT / "frontend/node_modules/@angular/core/package.json").read_text())["version"]
    manifest["software"]["maplibre"] = json.loads((ROOT / "frontend/node_modules/maplibre-gl/package.json").read_text())["version"]
    regions = dict(list(REGIONS.items())[:1]) if args.smoke else REGIONS
    manifest["regions"] = regions
    manifest["rendering"] = {"viewport": DIMENSIONS, "device_scale_factor": 1, "context": "one reused page per run",
                             "bbox_transport": "canonical bbox pinned by experimental request interception",
                             "browser": "headed Chrome", "memory": "not measured"}
    details = []
    external = {}
    state = {"variant": None, "body": EMPTY, "url": None, "freeze": False, "misses": []}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=False)
            manifest["software"]["chromium"] = browser.version
            context = browser.new_context(viewport=DIMENSIONS, device_scale_factor=1, service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def route_asset(route):
                url = route.request.url
                parsed = urlsplit(url)
                if url.startswith(ORIGIN) and parsed.path == "/api/poi":
                    state["browser_request"] = url
                    if state["variant"]:
                        start = time.perf_counter()
                        response = context.request.get(state["url"], headers={"Accept-Encoding": "identity"})
                        body = response.body()
                        state["api_ms"] = (time.perf_counter() - start) * 1000
                        state["received"] = body
                        route.fulfill(status=response.status, content_type="application/json", body=body)
                    else:
                        route.fulfill(content_type="application/json", body=state["body"])
                elif parsed.scheme in ("http", "https") and not url.startswith(ORIGIN):
                    if url not in external:
                        if state["freeze"]:
                            state["misses"].append(url)
                            route.abort()
                            return
                        response = route.fetch(timeout=30000, max_retries=1)
                        body = response.body()
                        headers = {k: v for k, v in response.headers.items()
                                   if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
                        external[url] = (response.status, headers, body)
                    status, headers, body = external[url]
                    route.fulfill(status=status, headers=headers, body=body)
                else:
                    route.continue_()

            context.route("**/*", route_asset)
            page.goto(ORIGIN + "/map", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("""() => {
                const host=document.querySelector('app-map-canvas');
                const c=host && window.ng?.getComponent(host);
                return c?.mapVisible() && c.map?.getLayer('poi-points') && c.map.loaded();
            }""", timeout=90000)
            page.evaluate(HOOK)
            manifest["rendering"].update(page.evaluate("window.rq2Map.configuration()"))
            manifest["rendering"]["basemap_style_urls"] = [url for url in external if "/styles/" in url]
            mask = ROOT / "frontend/public/map/colombia-region.geojson"
            manifest["rendering"]["local_mask_sha256"] = hashlib.sha256(mask.read_bytes()).hexdigest()
            if manifest["rendering"]["categories"]:
                raise RuntimeError("Expected the default empty category selection")
            manifest["fixtures"] = {}

            for city, bounds in regions.items():
                print(f"map {city}", flush=True)
                urls = {v: f"http://127.0.0.1:{port}/api/poi?" + urlencode({"bbox": ",".join(map(str, bounds))})
                        for v, port in PORTS.items()}
                payloads = [context.request.get(url, headers={"Accept-Encoding": "identity"}) for url in urls.values()]
                if any(r.status != 200 for r in payloads) or payloads[0].body() != payloads[1].body():
                    raise RuntimeError(f"{city}: RAW and FILTERED fixtures differ")
                full = payloads[0].json()
                if full["type"] != "FeatureCollection" or len(full["features"]) != 200:
                    raise RuntimeError(f"{city}: expected the normal 200 POIs")
                manifest["fixtures"][city] = full
                target = page.evaluate("(b) => window.rq2Map.camera([[b[0],b[1]],[b[2],b[3]]])", bounds)
                reset = {**target, "zoom": target["zoom"] - 0.08}
                manifest["cases"].append({"window": city, "bounds": bounds, "camera": target, "reset_zoom": reset["zoom"]})

                def move(camera, expected):
                    return page.evaluate("(args) => window.rq2Map.move(args)",
                                         {"camera": camera, "expected": [f["id"] for f in expected]})

                def settled():
                    page.wait_for_function("window.rq2Map.ready()", timeout=60000)

                state.update(variant=None, body=EMPTY, freeze=False)
                move(target, [])
                settled()
                move(reset, [])
                settled()
                state["freeze"] = True

                for repetition in range(-args.warmups, args.repetitions):
                    configurations = [("api", v, 200) for v in pair_order(repetition)]
                    rotation = repetition % len(COUNTS)
                    configurations += [("count", "fixture", n) for n in COUNTS[rotation:] + COUNTS[:rotation]]
                    for position, (mode, variant, count) in enumerate(configurations, 1):
                        start = time.monotonic()
                        state.update(variant=None, body=EMPTY, api_ms=None, received=None)
                        move(reset, [])
                        settled()
                        expected = full["features"][:count]
                        if mode == "api":
                            state.update(variant=variant, url=urls[variant])
                        else:
                            state["body"] = canonical({**full, "features": expected})
                        sample = move(target, expected)
                        submitted = sample.pop("submitted_features")
                        submitted_ids = sample.pop("submitted_ids")
                        rendered = sample.pop("rendered_ids")
                        original = [{**f, "properties": {**f["properties"], "poiId": f["id"]}} for f in expected]
                        if submitted != original or submitted_ids != [f["id"] for f in expected] or len(rendered) != count:
                            raise RuntimeError(f"{city}: submitted/rendered POIs differ")
                        if mode == "api" and state["received"] != payloads[0].body():
                            raise RuntimeError(f"{city}: measured response differs from the verified fixture")
                        if state["misses"]:
                            raise RuntimeError(f"Unprimed cartography in measured city: {state['misses'][:3]}")
                        if repetition >= 0:
                            metrics = {**sample, "api_ms": state["api_ms"]}
                            if mode == "count":
                                metrics = {key: value for key, value in metrics.items()
                                           if key in ("source_ack_ms", "render_ms", "post_response_to_source_ms")}
                            details.append({"window": city, "experiment": mode, "dataset": variant,
                                            "position": position, "sample": repetition + 1, "count": count,
                                            "submitted_count": len(submitted_ids), "rendered_count": len(rendered),
                                            "browser_request": state["browser_request"],
                                            "body_bytes": len(state["received"] if mode == "api" else state["body"]),
                                            "fixture_sha256": hashlib.sha256(canonical(expected)).hexdigest(), **metrics})
                            rows.extend({"window": city, "workload": f"{mode}_{count}/{key}", "dataset": variant,
                                         "sample": repetition + 1, "position": position, "unit": "ms", "value": value,
                                         "record_count": count}
                                        for key, value in metrics.items() if value is not None)
                        if mode == "api":
                            time.sleep(max(0, 0.7 - (time.monotonic() - start)))
                save(directory, "render-samples", details)
            manifest["browser_errors"] = errors
            browser.close()
    finally:
        save(directory, "render-samples", details)
        save(directory, "cartography", {url: {"status": status, "bytes": len(body),
                             "sha256": hashlib.sha256(body).hexdigest()}
                             for url, (status, headers, body) in external.items()})
