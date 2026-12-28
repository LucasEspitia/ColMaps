"""Only operate on a disposable physical copy of a stopped RQ2 volume."""
from contextlib import contextmanager
import json
import os
import platform
import shutil
import subprocess

from .config import HERE, load
from .infrastructure import run
from .validation import verified_cohort

VOLUME = "colmaps-rq2-osm231_rq2_postgres"
SOURCE = "/source/18/docker"
DATA = "/var/lib/postgresql/18/docker"
CONTROL = "Database cluster state:"


def docker(*args):
    return run(["docker", *args])


class Copy:
    def __init__(self, container):
        self.container = container

    def command(self, *cmd, sql=None, readonly=False):
        args = ["docker", "exec", "-i", "-u", "postgres"]
        if readonly:
            args += ["-e", "PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=120000"]
        result = subprocess.run([*args, self.container, *cmd], input=sql,
                                capture_output=True, text=True, encoding="utf-8", cwd=HERE)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
        return result.stdout.strip()

    def sql(self, db, sql, *, setup=False):
        return self.command("psql", "-h", "/tmp", "-U", "rq2", "-XqAt",
                            "-v", "ON_ERROR_STOP=1", "-d", db, sql=sql, readonly=not setup)

    def start(self):
        # No host socket, TCP port, shared service or external client.
        self.command("pg_ctl", "-D", DATA, "-l", "/tmp/pg.log", "-w", "start",
                     "-o", "-k /tmp -c listen_addresses=''")

    def stop(self):
        self.command("pg_ctl", "-D", DATA, "-w", "-m", "smart", "stop")


def check_stopped(reader=None):
    docker("volume", "inspect", VOLUME, "--format", "{{.Name}}")
    attached = docker("ps", "--no-trunc", "-q", "--filter", "volume=" + VOLUME).splitlines()
    if any(cid != reader for cid in attached):
        raise RuntimeError("RQ2 volume in use. No services were stopped. Arrange an offline copy manually.")


@contextmanager
def isolated(meta):
    check_stopped()
    history = load(HERE / verified_cohort()["record"])
    image = history["images"]["postgis/postgis:18-3.6"]
    info = json.loads(docker("info", "--format", "{{json .}}"))
    meta.update(volume=VOLUME, image=image, host=platform.platform(),
                docker={k: info[k] for k in ("ServerVersion", "KernelVersion", "OperatingSystem",
                                             "Architecture", "NCPU", "MemTotal")})
    if os.name == "nt" and shutil.disk_usage(HERE).free < 20 * 1024**3:
        raise RuntimeError("Need 20 GiB free for the private cluster")
    container = docker("run", "--rm", "-d", "--network", "none",
                       "--mount", f"type=volume,src={VOLUME},dst=/source,readonly",
                       "--entrypoint", "sleep", image, "infinity")
    copy = Copy(container)
    try:
        mounts = json.loads(docker("inspect", "--format", "{{json .Mounts}}", container))
        paths = {m["Destination"]: m for m in mounts}
        if (paths["/source"]["RW"] or paths["/var/lib/postgresql"]["Name"] == VOLUME
                or not paths["/var/lib/postgresql"]["RW"]):
            raise RuntimeError("Unsafe mount configuration")
        control = copy.command("pg_controldata", SOURCE)
        if not any(line.startswith(CONTROL) and line.split(":", 1)[1].strip() == "shut down"
                   for line in control.splitlines()):
            raise RuntimeError("Original PostgreSQL cluster is not cleanly shut down")
        meta["source_control"] = control
        print("Copying stopped RQ2 cluster to a private anonymous volume", flush=True)
        docker("exec", container, "bash", "-ec",
               'test ! -e "$PGDATA"; test -z "$(ls -A /source/18/docker/pg_tblspc)"; '
               'test "$(df -Pk /var/lib/postgresql | tail -1 | awk \'{print $4}\')" -gt 20971520; '
               'cp -a /source/18 /var/lib/postgresql/')
        check_stopped(container)
        if copy.command("pg_controldata", SOURCE) != control:
            raise RuntimeError("Source changed while copying")
        copy.start()
        try:
            yield copy
        finally:
            copy.stop()
    finally:
        # Only the new --rm container and its anonymous volume are discarded.
        docker("kill", container)
