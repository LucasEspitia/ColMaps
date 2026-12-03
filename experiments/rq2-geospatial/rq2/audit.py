"""Targeted follow-ups for the archived RQ2 SQL/HTTP audit."""

import argparse
from contextlib import ExitStack
import hashlib
import http.client
import os
from pathlib import Path
from urllib.parse import urlencode

from .config import DATABASES, REGIONS, PORTS, RESULTS, load
from .http import api_instances
from .infrastructure import read_only_connection
from .runner import pair_order, save, timestamp

QUERY = RESULTS / "query"
SQL = QUERY / "sql/20261202033556/metadata.json"
HTTP = QUERY / "http/20261202033748/metadata.json"
REPS = 5
INDEX = "CREATE INDEX rq2_audit_identity ON public.osm_features (osm_type, osm_id)"


def sql(result, checkpoint):
    import psycopg

    baseline = load(SQL)
    bounded = baseline["sql"]["viewport_200"]
    start = bounded.index("SELECT\n")
    projection = bounded[start:bounded.index("CROSS JOIN bounds b")].strip()
    order = bounded[bounded.index("ORDER BY"):]
    statements = {
        "bbox": bounded,
        "global": projection + "\n" + order,
        "bbox_count": baseline["sql"]["viewport_count"],
        "global_count": "SELECT count(*) FROM public.pois",
        "detail": baseline["sql"]["detail_join"],
    }
    result.update(statements=statements, repetitions=REPS, warmups=1, index_definition=INDEX,
                  indexes={}, rows=[], index_rollback_verified=False)
    identities = {case["window"]: case["input"] for case in baseline["cases"] if case["workload"] == "detail_join"}

    def execute(conn, statement, params=(), explain=False):
        prefix = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " if explain else ""
        return conn.execute(prefix + statement.replace("?", "%s"), params, prepare=False).fetchall()

    def sample(conns, phase, window, workload, params, count):
        statement = statements[workload]
        for repetition in range(-1, REPS):
            for position, variant in enumerate(pair_order(repetition), 1):
                plan = execute(conns[variant], statement, params, explain=True)[0][0][0]
                expected = 1 if workload.endswith("_count") else count
                if plan["Plan"]["Actual Rows"] != expected:
                    raise RuntimeError(f"Unexpected cardinality in {window}/{workload}")
                if repetition >= 0:
                    result["rows"].append(dict(phase=phase, window=window, workload=workload,
                        dataset=variant, sample=repetition + 1, position=position, record_count=count, explain=plan))
        checkpoint()

    with ExitStack() as stack:
        conns = {v: stack.enter_context(read_only_connection(db)) for v, db in DATABASES.items()}
        for variant, conn in conns.items():
            actual = conn.execute("SELECT current_database(), count(*) FROM public.pois").fetchone()
            if actual != (DATABASES[variant], 187787):
                raise RuntimeError(f"Wrong audit database: {actual}")
            result["indexes"][variant] = conn.execute(
                "SELECT tablename, indexname, indexdef FROM pg_indexes "
                "WHERE schemaname='public' AND tablename IN ('pois','osm_features') ORDER BY indexname"
            ).fetchall()
        for window, bounds in REGIONS.items():
            for workload in ("bbox", "global", "bbox_count", "global_count"):
                params = bounds if workload.startswith("bbox") else ()
                raw = execute(conns["raw"], statements[workload], params)
                if raw != execute(conns["filtered"], statements[workload], params):
                    raise RuntimeError("Audit variants returned different results")
                count = raw[0][0] if workload.endswith("_count") else len(raw)
                sample(conns, "viewport", window, workload, params, count)
        for window, identity in identities.items():
            sample(conns, "unindexed", window, "detail", identity, 1)

    try:
        with ExitStack() as stack:
            conns = {}
            for variant, database in DATABASES.items():
                conn = stack.enter_context(psycopg.connect(host=os.environ["DB_HOST"], port=os.environ["DB_PORT"],
                    dbname=database, user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                    options="-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=180000"))
                stack.callback(conn.rollback)
                if conn.execute("SELECT current_database()").fetchone()[0] != database:
                    raise RuntimeError("Wrong audit database")
                conn.execute(INDEX)
                conns[variant] = conn
            for window, identity in identities.items():
                sample(conns, "indexed", window, "detail", identity, 1)
    finally:
        with ExitStack() as stack:
            result["index_exists_after_test"] = {
                v: stack.enter_context(read_only_connection(db)).execute(
                    "SELECT to_regclass('public.rq2_audit_identity') IS NOT NULL").fetchone()[0]
                for v, db in DATABASES.items()
            }
        result["index_rollback_verified"] = not any(result["index_exists_after_test"].values())
        checkpoint()


def headers(result, checkpoint):
    result["instances"] = api_instances()
    result["requests"] = []
    result["accept_encoding"] = "identity"
    for case in load(HTTP)["cases"]:
        path = ("/api/poi?" + urlencode({"bbox": ",".join(map(str, case["input"]))})
                if case["workload"] == "viewport_200" else "/api/poi/" + case["input"])
        for variant, port in PORTS.items():
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            try:
                conn.request("GET", path, headers={"Accept": "application/json", "Accept-Encoding": "identity"})
                res = conn.getresponse()
                body = res.read()
                result["requests"].append({**case, "dataset": variant, "status": res.status,
                    "type": res.getheader("Content-Type"), "encoding": res.getheader("Content-Encoding"),
                    "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
            finally:
                conn.close()
    checkpoint()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("sql", "headers"))
    args = parser.parse_args()
    output = QUERY / "audit"
    output.mkdir(exist_ok=True)
    result = {"started_utc": timestamp(), "status": "running", "databases": DATABASES}
    identifier = f"{args.mode}-{result['started_utc'].replace(':', '').replace('+', '_')}"
    def checkpoint():
        save(output, identifier, result)
    try:
        {"sql": sql, "headers": headers}[args.mode](result, checkpoint)
        result["status"] = "complete"
    except BaseException as error:
        result.update(status="failed", error=str(error))
        raise
    finally:
        result["finished_utc"] = timestamp()
        checkpoint()
        print(output / f"{identifier}.json")


if __name__ == "__main__":
    main()
