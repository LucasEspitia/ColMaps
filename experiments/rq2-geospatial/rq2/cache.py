"""Complementary PostgreSQL shared-buffer sensitivity experiment."""
import argparse
import json
import re

from .cache_cluster import isolated
from .config import CONFIG, DATABASES, HERE, REGIONS, RESULTS, load
from .infrastructure import fingerprint, keep_awake
from .reproduction import allocate, emit
from .runner import git_metadata, pair_order, timestamp
from .validation import compare_pois, verified_cohort

BASE = RESULTS / "query/sql/20261202033556/metadata.json"
AUDIT = RESULTS / "query/audit/sql-2026-12-03T044155.696_0000.json"
WORK = ("viewport_200", "detail_join")
COLD = "buffer-cold"
WARM = "repeat-warm"
OBSERVER = "rq2_cache_observer"
CATALOG = """
WITH heaps AS (
  SELECT oid FROM pg_class WHERE oid IN ('public.pois'::regclass,'public.osm_features'::regclass)
  UNION SELECT reltoastrelid FROM pg_class
    WHERE oid IN ('public.pois'::regclass,'public.osm_features'::regclass) AND reltoastrelid<>0
), relations AS (SELECT oid FROM heaps UNION SELECT indexrelid FROM pg_index WHERE indrelid IN (SELECT oid FROM heaps))
SELECT json_build_object(
 'database',current_database(),'oid',(SELECT oid FROM pg_database WHERE datname=current_database()),
 'postgres',version(),'postgis',postgis_lib_version(),'read_only',current_setting('transaction_read_only'),
 'settings',(SELECT json_object_agg(name,setting||coalesce(' '||unit,'')) FROM pg_settings
 WHERE name IN ('shared_buffers','work_mem','effective_cache_size','random_page_cost','seq_page_cost',
 'max_parallel_workers_per_gather','max_parallel_workers','jit','effective_io_concurrency','autovacuum',
 'track_io_timing','block_size','shared_preload_libraries','io_method','parallel_setup_cost','enable_seqscan',
 'enable_indexscan','enable_bitmapscan','maintenance_work_mem','fsync','synchronous_commit')),
 'indexes',(SELECT json_agg(json_build_array(tablename,indexname,indexdef) ORDER BY indexname)
 FROM pg_indexes WHERE schemaname='public' AND tablename IN ('pois','osm_features')),
 'invalid',(SELECT count(*) FROM pg_index WHERE indrelid IN (SELECT oid FROM heaps)
 AND NOT (indisvalid AND indisready)),
 'files',(SELECT json_object_agg(oid::regclass::text,pg_relation_filenode(oid)) FROM relations),
 'pois',(SELECT count(*) FROM public.pois),'features',(SELECT count(*) FROM public.osm_features));
"""


def cases(regions):
    archive = load(BASE)
    if archive["databases"] != DATABASES or archive["windows"] != REGIONS:
        raise ValueError("Historical cohort or bounds changed")
    result = []
    for case in archive["cases"]:
        name, city, args = case["workload"], case["window"], case["input"]
        if city not in regions or name not in WORK:
            continue
        if name == WORK[0]:
            if args != REGIONS[city]:
                raise ValueError("Unexpected bounds")
            values = list(map(str, args))
        else:
            if not re.fullmatch("[NWR]", args[0]) or not re.fullmatch("[0-9]+", args[1]):
                raise ValueError("Unexpected OSM identity")
            values = [f"'{args[0]}'", args[1]]
        statement = archive["sql"][name]
        for value in values:
            statement = statement.replace("?", value, 1)
        result.append(dict(**case, statement=statement))
    if len(result) != len(regions)*2:
        raise ValueError("Missing or duplicate cases")
    return result


def verify_catalogs(catalogs):
    historic = load(AUDIT)["indexes"]
    original = load(BASE)["sql_server"]
    runs = load(HERE / verified_cohort()["record"])["runs"]
    for dataset, db in DATABASES.items():
        row = catalogs[dataset]
        counts = {t["table_name"]: t["row_count"] for r in runs if r["database"] == db for t in r["tables"]}
        if (row["indexes"] != historic[dataset] or row["invalid"] or
                row["database"] != db or row["read_only"] != "on" or
                row["pois"] != CONFIG["poi_count"] or row["features"] != counts["osm_features"] or
                any(row[key] != val for key, val in original[dataset].items())):
            raise RuntimeError(f"{db} differs from original versions, counts or 001/002 indexes. "
                               "Stop. Use an isolated matching snapshot without migration 003.")


def snapshot(copy, catalog):
    files = ",".join(str(int(n)) for n in catalog["files"].values())
    return json.loads(copy.sql(OBSERVER, f"""
      SELECT json_build_object('at',clock_timestamp(),'started',pg_postmaster_start_time(),
       'pages',count(*),'relations',coalesce(json_agg(DISTINCT relfilenode),'[]'::json))
      FROM pg_buffercache WHERE reldatabase={int(catalog['oid'])} AND relfilenode IN ({files});
    """))


def classify(before, previous, warmups):
    if before["started"] == previous or before["pages"] != 0:
        raise ValueError("Missing fresh postmaster or target pages already cached")
    if not warmups:
        return COLD
    if len(warmups) != 5 or any(x["started"] != before["started"] for x in warmups):
        raise ValueError("Incomplete warm-up series")
    return WARM


def explain(copy, database, case, n, started):
    # A single psql session per batch. Server timestamps precede each EXPLAIN.
    statement = ("SELECT json_build_object('at',clock_timestamp(),'started',pg_postmaster_start_time());\n"
                 "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + case["statement"] + ";\n")
    data = copy.sql(database, statement*n)
    decoder = json.JSONDecoder()
    rows = []
    for _ in range(n):
        stamp, end = decoder.raw_decode(data)
        data = data[end:].lstrip()
        plans, end = decoder.raw_decode(data)
        data = data[end:].lstrip()
        if stamp["started"] != started:
            raise RuntimeError("Unexpected postmaster change")
        rows.append(parse(stamp, plans[0], case["workload"]))
    if data:
        raise ValueError("Unexpected psql output")
    return rows


def parse(stamp, plan, workload):
    node = plan["Plan"]
    if node["Actual Rows"] != (200 if workload == WORK[0] else 1):
        raise ValueError("Unexpected result cardinality")
    return dict(**stamp, execution_ms=plan["Execution Time"], planning_ms=plan["Planning Time"],
                shared_hits=node["Shared Hit Blocks"], shared_reads=node["Shared Read Blocks"],
                explain=plan)


def schedule(selected):
    # Rotate the warm block among the six positions. Alternate dataset order.
    for turn in range(6):
        for i, case in enumerate(selected):
            warm = (i*5 + 1) % 6
            for dataset in pair_order(turn+i):
                yield case, dataset, turn == warm, turn+1-int(turn > warm)


def measure(copy, meta, samples, directory):
    previous = copy.sql(OBSERVER, "SELECT to_json(pg_postmaster_start_time());")
    previous = json.loads(previous)
    seen = {previous}
    for order, (case, dataset, warm, iteration) in enumerate(schedule(meta["cases"]), 1):
        n = 30 if warm else 1
        cat = meta["catalogs"][dataset]
        block = dict(order=order, dataset=dataset, window=case["window"], workload=case["workload"],
                     requested=WARM if warm else COLD, scheduled=n, reset="new private postmaster",
                     started_utc=timestamp())
        meta["blocks"].append(block)
        try:
            copy.stop()
            copy.start()
            before = block["before"] = snapshot(copy, cat)
            if before["started"] in seen:
                raise ValueError("Postmaster reused")
            seen.add(before["started"])
            classify(before, previous, [])
            previous = before["started"]
            warmups = block["warmups"] = []
            if warm:
                warmups.extend(explain(copy, cat["database"], case, 5, previous))
                ready = block["after_warmup"] = snapshot(copy, cat)
                if ready["pages"] == 0 or ready["started"] != previous:
                    raise ValueError("Could not verify warming")
            condition = classify(before, None, warmups)
            batch = explain(copy, cat["database"], case, n, previous)
            block["after"] = snapshot(copy, cat)
            if block["after"]["started"] != previous:
                raise RuntimeError("Postmaster changed during block")
            for i, sample in enumerate(batch):
                sample.update(block=order, iteration=i+1 if warm else iteration,
                              dataset=dataset, condition=condition, window=case["window"],
                              workload=case["workload"], database=cat["database"])
            emit(directory, f"block-{order:03}.json", batch)
            samples.extend(batch)
            block["successful"] = n
        except Exception as exc:
            block.update(error=str(exc), failed=n)
            raise
        finally:
            block["finished_utc"] = timestamp()
        print(order, case["window"], dataset, case["workload"], condition, n, flush=True)


def main():
    from .cache_report import report
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-regions", action="store_true")
    parser.add_argument("--measure", action="store_true", help="Default is preflight only")
    args = parser.parse_args()
    selected = cases(REGIONS if args.all_regions else ["bogota", "leticia"])
    directory = allocate("cache")
    print(directory, flush=True)
    meta = dict(started_utc=timestamp(), git=git_metadata(), cohort=verified_cohort(),
                files={p.name: fingerprint(p) for p in (BASE, AUDIT, HERE/"windows.json",
                       *sorted((HERE/"rq2").glob("*.py")))},
                cases=selected, blocks=[], measure=args.measure, status="failed",
                os_cache="uncontrolled", scheduled=35*2*len(selected) if args.measure else 0)
    samples = []
    try:
        with keep_awake() as awake, isolated(meta) as copy:
            meta["keep_awake"] = awake
            meta["catalogs"] = {d: json.loads(copy.sql(db, CATALOG)) for d, db in DATABASES.items()}
            verify_catalogs(meta["catalogs"])
            # The dblink comparison runs in a rolled-back transaction in the
            # private copy only, before starting fresh measured processes.
            comparison = compare_pois(DATABASES, private_socket=True,
                                      execute=lambda db, sql: copy.sql(db, sql, setup=True))
            meta["poi_validation"] = comparison
            if not comparison["equivalent"] or comparison["matched_ids"] != CONFIG["poi_count"]:
                raise RuntimeError("POI comparison failed")
            copy.sql("postgres", f"CREATE DATABASE {OBSERVER} TEMPLATE template0;", setup=True)
            copy.sql(OBSERVER, "CREATE EXTENSION pg_buffercache;", setup=True)
            meta["probe"] = [snapshot(copy, cat) for cat in meta["catalogs"].values()]
            print("Verified both historical catalogs and observer", flush=True)
            if args.measure:
                measure(copy, meta, samples, directory)
        meta["status"] = "complete" if args.measure else "verified"
    except Exception as exc:
        meta["error"] = str(exc)
        raise
    finally:
        meta["finished_utc"] = timestamp()
        report(directory, meta, samples)


if __name__ == "__main__":
    main()
