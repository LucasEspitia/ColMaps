"""Docker, database, executable and host utilities."""

from contextlib import contextmanager
import ctypes
import hashlib
import os
import re
import subprocess

from .config import COMPOSE, EXPECTED_OSM2PGSQL, HERE, OSM2PGSQL, RAW, RESULTS

TIMED = (
    "import subprocess,sys,time; start=time.perf_counter(); "
    "subprocess.run(sys.argv[1:],check=True); print('elapsed_seconds=' + "
    "str(time.perf_counter()-start), flush=True)"
)


def run(command, *, log=None):
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", cwd=HERE)
    if log:
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{command[:12]} failed\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def docker_compose(*args, **kwargs):
    return run([*COMPOSE, *args], **kwargs)


def psql(database, sql):
    return docker_compose("exec", "-T", "db", "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                          "-U", "rq2", "-d", database, "-c", sql)


def read_only_connection(database):
    import psycopg

    return psycopg.connect(
        host=os.environ["DB_HOST"], port=os.environ["DB_PORT"], user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"], dbname=database, autocommit=True, connect_timeout=10,
        options="-c default_transaction_read_only=on -c statement_timeout=120000",
    )


def tool(service, *args, **kwargs):
    return docker_compose("run", "--rm", "--no-deps", "-T", service, *args, **kwargs)


def verify_importer():
    output = tool("importer", "sh", "-ec",
                  'test "$(readlink -f "$(command -v osm2pgsql)")" = "$1"; printf "RQ2_IMPORTER_METADATA\n"; readlink -f "$1"; sha256sum "$1"; "$1" --version 2>&1',
                  "verify-osm2pgsql", OSM2PGSQL)
    _, marker, metadata = output.rpartition("RQ2_IMPORTER_METADATA\n")
    if not marker:
        raise RuntimeError(f"Could not read the RQ2 importer metadata\n{output}")
    executable, digest, version_output = metadata.split("\n", 2)
    matches = re.findall(r"\bosm2pgsql version (\S+)", version_output)
    if executable != OSM2PGSQL or matches != [EXPECTED_OSM2PGSQL]:
        raise RuntimeError(f"Expected osm2pgsql {EXPECTED_OSM2PGSQL}\n{output}")
    return {"version": matches[0], "path": executable, "sha256": digest.split()[0],
            "version_output": version_output}


def timed(service, *args, log):
    output = tool(service, "python", "-c", TIMED, *args, log=log)
    return float(output.rsplit("elapsed_seconds=", 1)[1])


def fingerprint(path):
    with path.open("rb") as source:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}


def container_pbf(path):
    return f"/raw/{path.name}" if path == RAW else "/results/" + path.relative_to(RESULTS).as_posix()


@contextmanager
def keep_awake():
    if os.name != "nt":
        yield False
        return
    request = ctypes.windll.kernel32.SetThreadExecutionState
    request.argtypes = [ctypes.c_uint32]
    request.restype = ctypes.c_uint32
    if not request(0x80000003):
        raise RuntimeError("Windows declined the keep-awake request")
    try:
        yield True
    finally:
        request(0x80000000)
