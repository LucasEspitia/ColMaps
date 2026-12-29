"""Project frozen ColMaps measurements into a public ZIP. No experiment entry points."""
import csv
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments"
R1 = EXP / "rq1"
R2 = EXP / "rq2-geospatial"
T = R2 / "results"
R3 = EXP / "rq3-ci"
RQ3 = R3 / "results"
OUT = ROOT / "zenodo/public/ColMaps-statistics.zip"
VARIANTS = ("raw", "filtered")
CITIES = "bogota medellin cartagena villa_de_leyva leticia".split()
SCENARIOS = "S0 S1 S2 S3 S4".split()
FILES = {}
SOURCES = {}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def emit(name, value, *sources):
    filename = name + ".json"
    FILES[filename] = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    SOURCES[filename] = [p.relative_to(ROOT).as_posix() for p in sources]


def match(value, pattern):
    require(isinstance(value, str) and re.fullmatch(pattern, value), "Unexpected field format")
    return value


def choice(value, options):
    require(value in options, "Unexpected categorical value")
    return value


def sha(value, length=64):
    return match(value, r"[a-f0-9]{%d}" % length)


def number(value):
    if isinstance(value, str):
        value = json.loads(value)
    require(type(value) in (int, float) and math.isfinite(value), "Expected finite measurement")
    return value


def nums(record, fields):
    return {k: number(record[k]) for k in fields.split()}


def flag(value):
    require(type(value) is bool, "Expected Boolean")
    return value


def version(value):
    return match(value, r"\d+(\.\d+){1,3}")


def revision(meta):
    return dict(commit=sha(meta["git"]["revision"], 40), dirty=flag(meta["git"]["dirty"]))


def rq1():
    root = R1 / "results"
    path = root / "inventory.json"
    inv = load(path)
    refs = {k: sha(inv["revisions"][k], 40) for k in "WAB"}
    script = R1 / "scripts/line-reuse.ps1"
    require(all(s in script.read_text() for s in refs.values()), "RQ1 snapshots disagree")
    shell = shutil.which("pwsh") or "powershell"
    data = json.loads(subprocess.check_output(
        [shell, "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference='Stop'; & ./experiments/rq1/scripts/line-reuse.ps1 | ConvertTo-Json -Compress"],
        cwd=ROOT))
    comparisons = {}
    file_ids = {}
    stems = {}
    for key, row in zip(("WA", "WB", "AB"), data, strict=True):
        c = inv["comparisons"][key]
        require(row["Pair"] == " -> ".join(key) and c["base"] == refs[key[0]]
                and c["target"] == refs[key[1]], "RQ1 pair mismatch")
        files = {x["file"]: x for x in c["rows"]}
        observations = []
        for x in c["lines"]["files"]:
            item = nums(x, "source target added deleted shared")
            item["fileId"] = file_ids.setdefault(x["file"], len(file_ids) + 1)
            stem, extension = x["file"].rsplit(".", 1)
            item["stemId"] = stems.setdefault(stem, len(stems) + 1)
            item["extension"] = choice(extension, ("ts", "html", "css"))
            if x["file"] in files:
                info = files[x["file"]]
                item.update(category=choice(info["category"], ("support", "service", "component")),
                            unchanged=flag(info["unchanged"]))
            else:
                require("frontend/src/" + x["file"] in c["added"], "Unclassified RQ1 file")
                item.update(category="added", unchanged=None)
            observations.append(item)
        for field in ("Source", "Target", "Added", "Deleted", "Shared"):
            require(sum(v[field.lower()] for v in observations) == row[field], "RQ1 totals differ")
        comparisons[key] = dict(observations=observations,
            files={k: nums(c["summary"][k], "unchanged baseline percent")
                   for k in ("all", "component", "service")},
            lines=nums(row, "Source Target Added Deleted Shared SourceRetainedPct TargetReusedPct"))
    emit("rq1/reuse", dict(revisions=refs, comparisons=comparisons), path, script,
         R1 / "scripts/inventory.mjs")
    browser, android = root / "browser-results.json", root / "android-relay-results.json"
    b = load(browser)
    cases = ["Packaged browser files without SSR"] + [
        f"SSR {mode} /{page}" for mode in ("default", "enlarged")
        for page in ("", "about", "search", "quality", "map")
    ] + ["Live PostGIS viewport, marker and detail", "Touch pan and filter refresh",
         "Injected 429 and real retry"]
    emit("rq1/validation", dict(chrome=version(b["chrome"]),
         browser=[dict(case=choice(x["name"], cases), status=choice(x["status"], ("PASS", "FAIL")))
                  for x in b["cases"]],
         android=[dict(endpoint=match(x["path"].split("?")[0], r"/api/poi(?:/N/\d+)?"),
                       **nums(x, "code features" if "features" in x else "code")) for x in load(android)]),
         browser, android)


def stats(x):
    return dict(**nums(x, "n mean median sample_sd q1 q3 iqr minimum maximum"),
                outliers=[number(i) for i in x["outliers"]])


def equivalence(x):
    fields = "matched_ids raw_only filtered_only name_changed tags_changed categories_changed marker_changed source_geometry_changed"
    return dict(**nums(x, fields), equivalent=flag(x["equivalent"]))


def storage(tables):
    indexes = ("osm_features_geom_idx", "pois_pkey", "pois_categories_idx", "pois_marker_geom_idx")
    return {choice(t["table_name"], ("osm_features", "pois")):
            dict(**nums(t, "row_count null_geometry_rows table_bytes index_bytes total_bytes"),
                 indexes={choice(k, indexes): number(v) for k, v in t["indexes"].items()})
            for t in tables}


def imports():
    sys.path.insert(0, str(R2))
    from rq2.reproduce_import_table import calculate
    rep = T / "repetitions/20261130092345/measurements.json"
    archived = T / "reproduced-import/2026-12-28T212627_692ffa2485/summary.json"
    a = load(rep)
    result = calculate(a)["metrics"]
    require(result == load(archived)["metrics"], "RQ2 recalculation differs")
    timing = "osm2pgsql_seconds poi_generation_seconds total_seconds"
    summary = {k: dict(**{d: stats(result[k][d]) for d in VARIANTS},
                       **nums(result[k], "mean_reduction_percent mean_speedup")) for k in timing.split()}
    runs = [dict(dataset=choice(x["dataset"], VARIANTS), tables=storage(x["tables"]),
                 **nums(x, "round position database_bytes " + timing)) for x in a["runs"]]
    checks = [dict(**nums(x, "round"), **equivalence(x)) for x in a["round_verifications"]]
    versions = a["versions"]
    settings = "jit fsync work_mem autovacuum max_wal_size shared_buffers server_encoding full_page_writes temp_tablespaces checkpoint_timeout synchronous_commit effective_cache_size maintenance_work_mem max_parallel_workers max_parallel_maintenance_workers"
    configs = ("experiments/rq2-geospatial/compose.yml", "experiments/rq2-geospatial/Dockerfile.importer",
               "data-pipeline/filters/02_validated_feature_scope.csv", "data-pipeline/filters/03_preparation_rules.json",
               "database/osm2pgsql/colmaps.lua", "database/scripts/build_pois.py",
               "database/migrations/001_create_pois.sql", "database/migrations/002_pois_marker_4326.sql")
    fingerprints = {k.replace("\\", "/"): v for k, v in a["config_fingerprints"].items()}
    emit("rq2/imports", dict(runs=runs, statistics=summary, equivalence=checks,
         docker=dict(version=version(a["docker"]["ServerVersion"]), **nums(a["docker"], "NCPU MemTotal")),
         configSHA256={k: sha(fingerprints[k]["sha256"]) for k in configs},
         compatibilityFixtureSHA256=sha(a["compatibility"]["fixture"]["sha256"]),
         failures=len(a["failures"]), resumes=len(a["resumes"]),
         unmeasured=[dict(dataset=choice(x["dataset"], VARIANTS), **nums(x, "round"))
                     for x in a["unmeasured_attempts"]],
         postgres=version(versions["postgres"].split()[0]), postgis=version(versions["postgis"]),
         osm2pgsql=version(versions["osm2pgsql"]), osmium=version(versions["osmium"].split()[2]),
         settings={k: match(a["postgres_settings"][k], r"on|off|UTF8|\d+(?: (?:kB|8kB|MB|s))?|")
                   for k in settings.split()}), rep, archived, R2 / "rq2/reproduce_import_table.py")
    one = T / "single/20261130063333"
    times = load(one / "timings.json")
    sizes = load(one / "sizes.json")
    check = T / "runs/20261202234345_cb2b109c"
    emit("rq2/single-import", dict(osmiumSeconds=number(times["osmium_filter_seconds"]),
         osm2pgsql=version(load(one / "configuration.json")["versions"]["osm2pgsql"]),
         datasets={d: dict(tables=storage(sizes[d]), **nums(times["datasets"][d],
                   "osm2pgsql_seconds poi_generation_seconds measured_total_seconds")) for d in VARIANTS}),
         one / "timings.json", one / "sizes.json", one / "configuration.json")
    emit("rq2/validation", dict(**revision(load(check / "manifest.json")),
         **equivalence(load(check / "validation.json"))), check / "manifest.json", check / "validation.json")
    names = {"raw": "colombia-260901.osm.pbf", "filtered": "colombia-colmaps.osm.pbf"}
    historical = load(one / "configuration.json")["inputs"]
    streams = load(one / "filtered-artifact.json")
    require(historical["regenerated_filtered"]["sha256"] == a["inputs"]["filtered"]["sha256"],
            "Unexpected filtered input")
    emit("rq2/geography", dict(doi=None,
         historicalFilteredSHA256=sha(historical["existing_filtered"]["sha256"]),
         existingOPL=sha(streams["existing_opl_sha256"]), regeneratedOPL=sha(streams["regenerated_opl_sha256"]),
         objectStreamEqual=flag(streams["object_stream_equal"]), files={
        k: dict(filename=names[k], sha256=sha(a["inputs"][k]["sha256"]),
                **nums(a["inputs"][k], "bytes")) for k in VARIANTS}), rep, one / "configuration.json", one / "filtered-artifact.json")


def case(x):
    return dict(window=choice(x["window"], CITIES),
                workload=match(x["workload"], r"viewport_200|viewport_count|detail_join|bbox_count|bbox|global_count|global|detail|(?:api_200|count_(?:50|100|200))/(?:api|source_ack|render|post_response_to_source|end_to_end|browser_http)_ms"))


def group(x):
    return dict(**case(x), dataset=choice(x["dataset"], (*VARIANTS, "fixture")))


def plan(node):
    # Only physical operations and counters. Never copy expressions or SQL literals.
    fields = ("Actual Rows", "Actual Loops", "Shared Hit Blocks", "Shared Read Blocks",
              "Rows Removed by Filter", "Rows Removed by Index Recheck", "Actual Total Time")
    result = {k: number(node[k]) for k in fields if k in node}
    result["Node Type"] = choice(node["Node Type"], (
        "Limit", "Sort", "Bitmap Heap Scan", "Bitmap Index Scan", "Index Scan",
        "Seq Scan", "Gather", "Aggregate", "Nested Loop", "Index Only Scan",
        "Gather Merge", "Hash Join", "Hash", "Result", "Materialize", "BitmapAnd",
        "Subquery Scan", "CTE Scan", "Memoize", "Unique", "Merge Join"))
    if "Index Name" in node:
        result["Index Name"] = choice(node["Index Name"], ("pois_marker_geom_idx",
            "pois_pkey", "pois_categories_idx", "osm_features_geom_idx", "rq2_audit_identity"))
    if "Plans" in node:
        result["Plans"] = [plan(child) for child in node["Plans"]]
    return result


def queries():
    root = T / "query"
    final = load(root / "final-summary.json")
    fields = "n median_ms mean_ms sample_sd_ms p95_ms"
    for mode, run in (("sql", "20261202033556"), ("http", "20261202033748")):
        base = root / mode / run
        meta = load(base / "metadata.json")
        observations = []
        for x in rows(base / "samples.csv"):
            entry = dict(**group(x), **nums(x, "sample position latency_ms record_count"))
            if mode == "sql":
                entry.update(nums(x, "planning_ms"))
            else:
                entry.update(**nums(x, "response_bytes status"), body_sha256=sha(x["body_sha256"]),
                             json_sha256=sha(x["json_sha256"]),
                             equivalent=flag(json.loads(x["equivalent"].lower())),
                             valid_count=flag(json.loads(x["valid_count"].lower())))
            observations.append(entry)
        source = [base / p for p in ("metadata.json", "samples.csv", "summary.json")]
        summary = [dict(**group(x), **nums(x, fields)) for x in load(source[2])]
        require(len(observations) == sum(x["n"] for x in summary), "Mismatch in baseline count")
        if mode == "sql":
            source.append(base / "plans.json")
            for row, x in zip(observations, load(source[-1]), strict=True):
                require(all(row[k] == x[k] for k in row), "SQL plan/sample mismatch")
                row["plan"] = plan(x["explain"]["Plan"])
        details = {}
        for x in meta["cases"]:
            if x["workload"] == "detail_join":
                identity = x["input"] if mode == "http" else "/".join(x["input"])
                details[choice(x["window"], CITIES)] = match(identity, r"[NWR]/\d+")
        emit("rq2/" + mode, dict(**nums(meta, "repetitions warmups"), detailPOIs=details,
             cache_reset=flag(meta["cache_reset"]), repository_sha256=sha(meta["repository_sha256"]),
             cohort_sha256=sha(meta["cohort_sha256"]), observations=observations, statistics=summary), *source)
    audit = root / "audit/sql-2026-12-03T044155.696_0000.json"
    headers = root / "audit/headers-2026-12-03T044326.976_0000.json"
    sql = load(audit)
    phases = ("viewport", "indexed", "unindexed")
    emit("rq2/query-audit", dict(**nums(sql, "repetitions warmups"),
         regions={k: [number(n) for n in final["regions"][k]] for k in CITIES},
         rollback=flag(sql["index_rollback_verified"]),
         probes=[dict(**group(x), **nums(x, "status bytes"), sha256=sha(x["sha256"]),
                      encoding=choice(x["encoding"], (None, "gzip", "br")),
                      type=choice(x["type"], ("application/json; charset=utf-8",)))
                 for x in load(headers)["requests"]],
         observations=[dict(**group(x), phase=choice(x["phase"], phases),
                            **nums(x, "position sample record_count"),
                            execution_ms=number(x["explain"]["Execution Time"]),
                            planning_ms=number(x["explain"]["Planning Time"]), plan=plan(x["explain"]["Plan"])
                            ) for x in sql["rows"]],
         statistics=[dict(**case(x), phase=choice(x["phase"], phases),
                          **{d: dict(**nums(x[d], fields + " record_count"),
                             **nums(x[d]["plan"], "median_rows_examined_estimate median_shared_hits median_shared_reads"))
                             for d in VARIANTS}) for x in final["followups"]]),
         audit, headers, root / "final-summary.json")


def rendering():
    from rq2.rendering import canonical
    root = T / "runs/20261203050815_6aeeeb32"
    meta = load(root / "manifest.json")
    config = meta["rendering"]
    samples = []
    for x in load(root / "render-samples.json"):
        city = choice(x["window"], CITIES)
        expected = meta["fixtures"][city]["features"][:x["count"]]
        require(hashlib.sha256(canonical(expected)).hexdigest() == x["fixture_sha256"],
                "Render fixture mismatch")
        keys = "sample position count submitted_count rendered_count post_response_to_source_ms source_ack_ms render_ms"
        if x["experiment"] == "api":
            keys += " body_bytes browser_http_ms end_to_end_ms api_ms"
        samples.append(dict(window=city, dataset=choice(x["dataset"], (*VARIANTS, "fixture")),
                            experiment=choice(x["experiment"], ("api", "count")),
                            fixture_sha256=sha(x["fixture_sha256"]), **nums(x, keys)))
    require(len(samples) == 750, "Incomplete rendering results")
    emit("rq2/rendering", dict(**revision(meta), **nums(meta, "repetitions warmups"),
         software={k: version(meta["software"][k]) for k in "python osm2pgsql playwright angular maplibre chromium".split()},
         viewport=nums(config["viewport"], "width height"), canvas=[number(v) for v in config["canvas"]],
         scale=number(config["device_scale_factor"]), mask_sha256=sha(config["local_mask_sha256"]),
         observations=samples, statistics=[dict(**group(x), **nums(x, "n mean median sample_sd p95"))
                                          for x in load(root / "summary.json")]),
         root / "manifest.json", root / "render-samples.json", root / "summary.json", R2 / "rq2/rendering.py")


def cache():
    root = T / "cache/2026-12-28T213632_74ecf9ae23"
    meta, summary = load(root / "metadata.json"), load(root / "summary.json")
    paths = [root / f"block-{i:03}.json" for i in range(1, 49)]
    conditions = ("buffer-cold", "repeat-warm")
    fields = "execution_ms planning_ms shared_hits shared_reads"
    blocks = []
    for x, path in zip(meta["blocks"], paths, strict=True):
        blocks.append(dict(**group(x), **nums(x, "order scheduled successful"),
                           condition=choice(x["requested"], conditions),
                           pagesBefore=number(x["before"]["pages"]), pagesAfter=number(x["after"]["pages"]),
                           pagesAfterWarmup=number(x["after_warmup"]["pages"]) if "after_warmup" in x else None,
                           warmups=[nums(w, fields) for w in x["warmups"]],
                           observations=[dict(**nums(v, "block iteration " + fields),
                                              condition=choice(v["condition"], conditions),
                                              plan=plan(v["explain"]["Plan"])) for v in load(path)]))
    require(sum(len(x["observations"]) for x in blocks) == meta["successful"], "Cache sample count")
    emit("rq2/cache", dict(**revision(meta), **nums(meta, "scheduled successful failed unattempted"),
         validation=dict(**equivalence(meta["poi_validation"]), **nums(meta["poi_validation"], "raw_invalid filtered_invalid")), blocks=blocks,
         groups=[dict(**group(x), condition=choice(x["condition"], conditions),
                      **{k: stats(x[k]) for k in fields.split()}) for x in summary["groups"]],
         comparisons=[dict(**group(x), **nums(x, "cold_minus_warm_median_ms")) for x in summary["comparisons"]]),
         root / "metadata.json", root / "summary.json", *paths)


PIPELINES = ("baseline", "advanced")
BROWSER = "performance accessibility bestPractices seo lcpMs cls tbtMs canvasVisibleMs"
STEPS = (
    "Set up job", "Checkout repository", "Set up Node.js", "Install dependencies", "Lint",
    "Unit tests", "Build", "Post Set up Node.js", "Post Checkout repository", "Complete job",
    "HTTP tests", "Install browser audit dependencies", "Install Chromium and system dependencies",
    "Build production images", "Start and verify the isolated stack", "Run Playwright",
    "Load deterministic Lighthouse map fixture", "Collect Lighthouse samples",
    "Assert Lighthouse scores", "Assert map canvas readiness", "Collect logs and remove the isolated stack",
    "Upload Playwright reports, traces, and Compose logs", "Upload Lighthouse reports and assertion results",
)


def distribution(x):
    return nums(x, "n median min max iqr" if x["n"] else "n")


def rq3_stats(temp):
    # analyse.mjs writes statistics and tables beside its input. Give it copies only.
    inputs = [RQ3 / name for name in ("dataset/results.json", "submissions.json", "pairs.json",
              "scenarios.json", "attempt-evidence.json", "excluded-setup.json")]
    (temp / "dataset").mkdir()
    (temp / "tables").mkdir()
    for source in inputs:
        shutil.copyfile(source, temp / source.relative_to(RQ3))
    subprocess.run(["node", RQ3 / "analyse.mjs", temp], check=True)
    s = load(temp / "statistics.json")
    require(s == load(RQ3 / "statistics.json"), "RQ3 statistics mismatch")
    for name in ("a-detection", "b-cost", "c-latency", "d-browser"):
        table = Path("tables") / (name + ".tex")
        require((temp / table).read_text(encoding="utf8") == (RQ3 / table).read_text(encoding="utf8"),
                "RQ3 table mismatch")
    emit("rq3/statistics", dict(
        rows=[dict(scenario=choice(x["scenario"], SCENARIOS), pipeline=choice(x["pipeline"], PIPELINES),
                   **nums(x, "n detections"), **{k: distribution(x[k]) for k in ("execution", "queue", "detectionLatency")})
              for x in s["rows"]],
        browser={k: {m: distribution(s["browser"][k][m]) for m in BROWSER.split()} for k in ("S0", "S3", "S4")},
        **nums(s, "cleanDifferenceOfMediansSeconds s3AriaSamples"),
        cleanPairedOverheadSeconds=distribution(s["cleanPairedOverheadSeconds"]),
        withinBlockCanvasDeltaMs=distribution(s["withinBlockCanvasDeltaMs"])),
        RQ3 / "statistics.json", RQ3 / "analyse.mjs", *inputs)


def job(label):
    if label == "Playwright and Lighthouse CI":
        return "browser"
    return match(label, r"Frontend . Angular|Backend . NestJS").split()[0].lower()


def rq3(temp):
    rq3_stats(temp)
    freeze = load(RQ3 / "freeze.json")
    commits = {choice(x["scenario"], SCENARIOS): sha(x["sha"], 40) for x in load(RQ3 / "scenarios.json")}
    thresholds = {}
    for name in ("lighthouserc.cjs", "assert-map-readiness.mjs", "fixture.sql",
                 "map-audit-fixture.sql", "basemap-fixture.mjs"):
        path = R3 / name
        hashes = set()
        for commit in commits.values():
            blob = subprocess.check_output(["git", "show", commit + ":" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
            hashes.add(hashlib.sha256(blob).hexdigest())
        require(len(hashes) == 1 and path.read_bytes().replace(b"\r\n", b"\n") == blob, "RQ3 config drift")
        thresholds[name] = hashes.pop()
    lh = (R3 / "lighthouserc.cjs").read_text(encoding="utf8")
    gates = {}
    for metric in ("aria-hidden-focus", "categories:performance", "categories:accessibility",
                   "categories:best-practices", "categories:seo"):
        level, score = re.search("'" + metric + r"': \['(error|warn)', \{ minScore: ([\d.]+), aggregationMethod: 'median'", lh).groups()
        gates[metric] = dict(level=level, medianMinimum=float(score))
    canvas = (R3 / "assert-map-readiness.mjs").read_text(encoding="utf8")
    emit("rq3/protocol", dict(baseSha=sha(freeze["baseSha"], 40), protocolSha=sha(freeze["protocolSha"], 40),
         scenarioShas=commits, repetitions=number(freeze["repetitions"]),
         order=[match(v, "[0-4]{5}") for v in freeze["order"]], gitBlobSHA256=thresholds,
         lighthouse=gates, samples=int(re.search(r"numberOfRuns: (\d+)", lh)[1]),
         canvasMaximumMedianMs=int(re.search(r"const thresholdMs = (\d+)", canvas)[1])),
         RQ3 / "freeze.json", RQ3 / "scenarios.json", R3 / "phase4a/PROTOCOL.md", *(R3 / n for n in thresholds))
    source = RQ3 / "dataset/results.json"
    data = load(source)
    pairs = {}
    for x in load(RQ3 / "pairs.json"):
        k = match(x["pair"], r"block-0[1-6]-S[0-4](?:-replacement-1)?")
        valid = flag(x["valid"])
        pairs[k] = dict(**nums(x, "block retry"), valid=valid,
                        exclusion=None if valid else "Chromium dependency installation HTTP 403")
    require({k for k, p in pairs.items() if not p["valid"]} == {"block-02-S0", "block-03-S3"},
            "Exclusion record changed")
    starts = {}

    def identity(x):
        pair = choice(x["pair"], pairs)
        return dict(pair=pair, pipeline=choice(x["pipeline"], PIPELINES),
                    scenario=choice(x["scenario"], SCENARIOS))

    attempts = []
    for x in data["runs"]:
        starts[x["pair"], x["pipeline"]] = datetime.fromisoformat(x["firstJobStartedAt"])
        attempts.append(dict(**identity(x), **pairs[x["pair"]], checkoutSha=sha(x["checkoutSha"], 40),
            outcome=choice(x["outcome"], ("invalid", "blocking", "undetected", "clean_pass")),
            **nums(x, "queueSeconds executionSeconds"),
            firstDetectionSeconds=number(x["firstDetectionSeconds"]) if x["firstDetectionSeconds"] is not None else None,
            detector=choice(x["firstDetectionStep"], STEPS) if x.get("firstDetectionStep") else None,
            detectorJob=job(x["firstDetectionJob"]) if x.get("firstDetectionJob") else None))
    require(len(starts) == len(attempts) == 64, "Missing or duplicate attempts")
    emit("rq3/attempts", attempts, source, RQ3 / "pairs.json", RQ3 / "EVIDENCE.md")
    for kind in ("jobs", "steps"):
        records = []
        for x in data[kind]:
            origin = starts[x["pair"], x["pipeline"]]
            row = dict(**identity(x), job=job(x["job"]),
                       conclusion=choice(x["conclusion"], ("success", "failure", "skipped")))
            if kind == "steps":
                row["step"] = choice(x["step"], STEPS)
            if x["durationSeconds"] is not None:
                row.update(nums(x, "durationSeconds"))
                for key in ("startedAt", "completedAt"):
                    row[key + "OffsetSeconds"] = (datetime.fromisoformat(x[key]) - origin).total_seconds()
            records.append(row)
        emit("rq3/" + kind, records, source)
    tests = {"renders the home page on the server and navigates to discovery": "home",
             "loads the map, filters real viewport results, and opens a rendered POI": "map"}
    pw = RQ3 / "dataset/playwright.csv"
    journeys = [dict(pair=choice(x["pair"], pairs), test=tests[x["title"]],
                     outcome=choice(x["outcome"], ("passed", "failed")), **nums(x, "durationMs")) for x in rows(pw)]
    audits = [dict(**identity(x), **nums(x, BROWSER + " sample poiCount auditDurationMs")) for x in data["audits"]]
    aria = [dict(**identity(x), ordinal=i, **nums(v, "score failingNodes"))
            for x in load(RQ3 / "attempt-evidence.json") if pairs[x["pair"]]["valid"]
            for i, v in enumerate(x.get("aria", []), 1) if x["scenario"] == "S3"]
    require((len(journeys), len(audits), len(aria)) == (48, 54, 18), "Incomplete browser evidence")
    emit("rq3/browser", dict(playwright=journeys, lighthouse=audits, s3AriaHiddenFocus=aria),
         pw, source, RQ3 / "attempt-evidence.json", RQ3 / "pairs.json")


def payload(temp):
    rq1()
    imports()
    queries()
    rendering()
    cache()
    rq3(temp)
    FILES["README.md"] = GUIDE.encode()
    manifest = dict(sources=SOURCES, geography="rq2/geography.json",
                    generator="zenodo/scripts/sanitize-artifacts.py",
                    sourceRoot="ColMaps repository", coverage="Recorded results, not manuscript-certified")
    FILES["DATA_MANIFEST.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return FILES


GUIDE = """# ColMaps reproducibility data

DATA_MANIFEST.json maps generated JSON to repository inputs. INVENTORY.tsv
lists payload digests and byte counts. SHA256SUMS also covers the inventory.
No geographic files are embedded. Identify the separate Colombia OSM deposit
by the filenames and hashes in rq2/geography.json. Its DOI is unverified.
files.filtered is the regenerated benchmark input. An earlier PBF had a
different file hash but the same recorded OPL object-stream digest.

RQ1. W = web, A = Capacitor, B = mobile adaptation. WA means W to A.
Shared = Source - Deleted = Target - Added. Retention divides shared lines
by source lines. Target reuse divides by target lines. Multiply by 100.
Exclude added rows from baseline counts. Component reuse requires unchanged
TypeScript and unchanged baseline HTML and CSS files sharing its stemId.
The all-files count evaluates each file independently.
Counts use the pinned Git snapshots and the line-reuse.ps1 source filter.
Android rows are ordered relay observations, not independent user trials.

RQ2. Use imports for the four paired rounds, never pool the earlier single
import. Reduction = 100 * (1 - filtered mean / raw mean). Timings are seconds
for imports and ms for queries, cache and rendering. Storage is in bytes.
Each import used a new database. Docker and operating system caches were
uncontrolled. The API observations cover five viewport windows. The index
follow-up compares a temporary identity index with the unindexed join.
Validation contains ID and attribute comparison counts. Geometry null counts
belong to the indicated tables. Outlier lists identify observations, retained
in the summaries. Query audit follow-ups are separate from baseline samples.
Plans include operations and counters only. Rendering used one reused headed
Chrome page with pinned viewport bounds. Fixture hashes cover ordered feature
lists. Cache blocks separate PostgreSQL buffer conditions. OS and disk caches
were uncontrolled. Dirty revisions identify HEAD, not complete working trees.

RQ3. S0 control, S1 missing category trimming, S2 inert map, S3 aria-hidden
map, S4 delayed boundaries. Exclude BOTH members of invalid pairs. Match
by pair and pipeline. Count blocking outcomes per valid arm. Detection runs
from first job start to relevant failing step completion. Null means absent.
Job and step offsets are seconds from that same origin. Skipped steps have
no measured duration. For S0 take the median of advanced minus baseline
within pairs. For browser metrics take medians of three Lighthouse samples
per attempt, then summarize six attempt medians. For canvas change subtract
S0 from S4 within each block before summarizing. The separate readiness gate
fails above the median threshold. S3 aria ordinals reflect evidence order.
IQR uses linearly interpolated quartiles. The original full-data analyses
require the private inputs. This extract is for numerical verification.
"""


def package(path, files):
    # Adapt archive.py build/add for generated bytes only. Preserve its checksum
    # coverage: inventory covers payload, SHA256SUMS also covers inventory.
    checks = []
    inventory = ["sha256\tbytes\tpath"]
    with zipfile.ZipFile(path, "x") as archive:
        def write(name, data):
            archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)

        def add(name, data):
            digest = hashlib.sha256(data).hexdigest()
            checks.append(f"{digest}  {name}")
            inventory.append(f"{digest}\t{len(data)}\t{name}")
            write(name, data)

        for name, data in sorted(files.items()):
            add(name, data)
        add("INVENTORY.tsv", ("\n".join(inventory) + "\n").encode())
        write("SHA256SUMS", ("\n".join(checks) + "\n").encode())


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11+ required")
    if OUT.parent.resolve() != ROOT / "zenodo/public":
        raise SystemExit("Refusing redirected release directory")
    if OUT.exists():
        raise SystemExit("Archive already exists. Move the prior release before rebuilding.")
    OUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        files = payload(Path(temp))
        path = Path(temp) / OUT.name
        package(path, files)
        subprocess.run([sys.executable, "-IB", str(RQ3 / "archive.py"), "verify", str(path)],
                       check=True)
        with zipfile.ZipFile(path) as archive:
            if set(archive.namelist()) != set(files) | {"INVENTORY.tsv", "SHA256SUMS"}:
                raise ValueError("Unexpected archive members")
            if any(archive.read(k) != v for k, v in files.items()):
                raise ValueError("Payload changed")
        with path.open("rb") as src, OUT.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    print(OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
