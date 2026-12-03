"""SQL workloads taken from the production repository."""

import re

from .config import CONFIG, DATABASES
from .infrastructure import read_only_connection

def queries(source):
    detail, viewport = re.findall(r"\x60\s*((?:SELECT|WITH bounds AS)\b.*?)\x60",
                                  source.read_text(encoding="utf-8"), re.S)
    viewport = viewport.replace("$" + "{categoryFilter}", "").strip()
    if not viewport.endswith("LIMIT 200") or "LEFT JOIN public.osm_features" not in detail:
        raise RuntimeError("POI repository changed; review the benchmark workloads")
    select = re.search(r"\n\s*SELECT\s+p\.osm_type", viewport)
    where = viewport[viewport.index("FROM public.pois"):viewport.index("ORDER BY")]
    return {"viewport_200": viewport, "viewport_count": viewport[:select.start()] + "\nSELECT count(*) " + where,
            "detail_join": detail.strip()}


def sql_cases(stack, windows, source, metadata):
    statements = queries(source)
    metadata["sql"] = statements
    connections = {}
    for variant, database in DATABASES.items():
        conn = stack.enter_context(read_only_connection(database))
        actual, read_only, version, postgis, count = conn.execute(
            "SELECT current_database(), current_setting('transaction_read_only'), "
            "version(), postgis_lib_version(), (SELECT count(*) FROM public.pois)"
        ).fetchone()
        if (actual, read_only, count) != (database, "on", CONFIG["poi_count"]):
            raise RuntimeError(f"Unexpected database, access mode or POI count: {actual}, {read_only}, {count}")
        metadata.setdefault("sql_server", {})[variant] = {"postgres": version, "postgis": postgis}
        connections[variant] = conn

    def execute(variant, statement, params, explain=False):
        prefix = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " if explain else ""
        return connections[variant].execute(
            prefix + statement.replace("?", "%s"), params, prepare=False
        ).fetchall()

    for window, bbox in windows.items():
        first = execute("raw", statements["viewport_200"], bbox)
        if not first:
            raise RuntimeError(f"{window}: no POI found for detail workload")
        for name, params in (("viewport_200", bbox), ("viewport_count", bbox), ("detail_join", first[0][:2])):
            statement = statements[name]
            raw = first if name == "viewport_200" else execute("raw", statement, params)
            if raw != execute("filtered", statement, params):
                raise RuntimeError(f"{window}/{name}: SQL results differ")
            count = raw[0][0] if name == "viewport_count" else len(raw)
            if name == "detail_join" and count != 1:
                raise RuntimeError(f"{window}: missing detail record")
            yield window, name, list(params), (statement, count), execute


