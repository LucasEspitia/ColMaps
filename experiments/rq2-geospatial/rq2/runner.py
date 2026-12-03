"""Run lifecycle, scheduling and output."""

from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import json
import os
import platform
import subprocess
import time
import uuid

from .config import CONFIG, DATABASES, REGIONS, RESULTS, ROOT

PAIR_INTERVAL = CONFIG["http_pair_interval_seconds"]


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def pair_order(index, *, imports=False):
    raw_first = index % 4 in (0, 3) if imports else index % 2 == 0
    return ("raw", "filtered") if raw_first else ("filtered", "raw")


def git_metadata():
    if os.getenv("RQ2_GIT"):
        return json.loads(os.environ["RQ2_GIT"])
    try:
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                           stderr=subprocess.DEVNULL).strip()

        status = git("status", "--porcelain")
        return {"revision": git("rev-parse", "HEAD"), "dirty": bool(status), "status": status.splitlines()}
    except (OSError, subprocess.CalledProcessError):
        return {"revision": None, "dirty": None}


def save(directory, name, value):
    path = directory / f"{name}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    for attempt in range(5):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.25 * (attempt + 1))


@contextmanager
def execution(experiment, repetitions, warmups, smoke=False):
    git = git_metadata()
    ident = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "_" + uuid.uuid4().hex[:8]
    directory = RESULTS / "runs" / ident
    directory.mkdir(parents=True)
    manifest = {"run_id": ident, "experiment": experiment, "started_utc": timestamp(),
                "status": "running", "smoke": smoke, "repetitions": repetitions, "warmups": warmups,
                "databases": DATABASES if experiment != "import" else [],
                "regions": REGIONS if experiment in ("sql", "http") else {},
                "software": {"python": platform.python_version()}, "git": git,
                "environment": {"platform": platform.platform(), "cache_reset": False},
                "cases": []}
    save(directory, "manifest", manifest)
    print(f"Results: {directory}", flush=True)
    try:
        yield directory, manifest
    except BaseException as error:
        manifest.update(status="failed", error=str(error))
        raise
    else:
        manifest["status"] = "complete"
    finally:
        manifest["finished_utc"] = timestamp()
        save(directory, "manifest", manifest)


def write_samples(directory, rows):
    if rows:
        keys = list(dict.fromkeys(key for row in rows for key in row))
        with (directory / "samples.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)


def paired_series(mode, cases, count, warmups, rows, plans, metadata):
    for index, (window, name, input_value, target, execute) in enumerate(cases):
        print(f"{mode} {window} {name}", flush=True)
        metadata["cases"].append({"window": window, "workload": name, "input": input_value})
        for repetition in range(-warmups, count):
            start = time.monotonic()
            order = pair_order(index + repetition)
            pair = []
            for position, variant in enumerate(order, 1):
                row = {"window": window, "workload": name, "sample": repetition + 1,
                       "position": position, "dataset": variant, "unit": "ms"}
                if mode == "sql":
                    statement, expected = target
                    plan = execute(variant, statement, input_value, explain=True)[0][0][0]
                    if plan["Plan"]["Actual Rows"] != (1 if name == "viewport_count" else expected):
                        raise RuntimeError(f"{window}/{name}: unexpected actual row count")
                    row.update(latency_ms=plan["Execution Time"], planning_ms=plan["Planning Time"],
                               record_count=expected)
                    if repetition >= 0:
                        plans.append({**row, "explain": plan})
                else:
                    sample, _ = execute(variant, target)
                    row.update(sample)
                pair.append(row)
            if mode == "http":
                equal = (pair[0]["json_sha256"] == pair[1]["json_sha256"]
                         and all(row["status"] == 200 for row in pair))
                valid_count = all(1 <= row["record_count"] <= (200 if name == "viewport_200" else 1) for row in pair)
                for row in pair:
                    row.update(equivalent=equal, valid_count=valid_count)
                if not equal or not valid_count:
                    rows.extend(pair)
                    raise RuntimeError(f"{window}/{name}: HTTP status, payload or count failed validation")
                time.sleep(max(0, PAIR_INTERVAL - (time.monotonic() - start)))
            if repetition >= 0:
                rows.extend(pair)


