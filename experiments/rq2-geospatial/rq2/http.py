"""HTTP workloads and runtime verification of the isolated APIs."""

import hashlib
import http.client
import json
import time
from urllib.parse import urlencode

from .config import CONFIG, DATABASES, PORTS
from .infrastructure import docker_compose, run

PAIR_INTERVAL = CONFIG["http_pair_interval_seconds"]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def api_instances():
    ids = [docker_compose("ps", "-q", f"api-{variant}") for variant in PORTS]
    if not all(ids):
        raise RuntimeError("Start both experimental APIs first")
    output = run(["docker", "inspect", *ids])
    instances = {}
    for variant, container in zip(PORTS, json.loads(output), strict=True):
        env = dict(item.split("=", 1) for item in container["Config"]["Env"] if "=" in item)
        port = container["NetworkSettings"]["Ports"].get("3000/tcp")
        expected_port = [{"HostIp": "127.0.0.1", "HostPort": str(PORTS[variant])}]
        if (not container["State"]["Running"] or env.get("DB_NAME") != DATABASES[variant]
                or env.get("DB_HOST") != "db" or port != expected_port):
            raise RuntimeError(f"The {variant} API is not running with the expected database and binding")
        instances[variant] = {"image_id": container["Image"], "database": env["DB_NAME"],
                              "port": PORTS[variant]}
    if instances["raw"]["image_id"] != instances["filtered"]["image_id"]:
        raise RuntimeError("The two APIs must use the exact same image")
    for variant, port in PORTS.items():
        deadline = time.monotonic() + 30
        while True:
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            try:
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                response.read()
                if response.status == 200:
                    break
            except (OSError, http.client.HTTPException):
                pass
            finally:
                connection.close()
            if time.monotonic() >= deadline:
                raise RuntimeError(f"The {variant} API did not become ready")
            time.sleep(0.5)
    return instances


def http_cases(stack, windows):
    connections = {v: http.client.HTTPConnection("127.0.0.1", port, timeout=120) for v, port in PORTS.items()}
    for connection in connections.values():
        stack.callback(connection.close)

    def execute(variant, path):
        conn = connections[variant]
        start = time.perf_counter()
        conn.request("GET", path, headers={"Accept": "application/json", "Accept-Encoding": "identity"})
        response = conn.getresponse()
        body = response.read()
        latency = (time.perf_counter() - start) * 1000
        data = None
        if response.getheader("Content-Type", "").startswith("application/json"):
            try:
                data = json.loads(body)
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        row = {
            "latency_ms": latency, "response_bytes": len(body), "status": response.status,
            "record_count": len(data["features"]) if isinstance(data, dict) and "features" in data
                            else int(isinstance(data, dict) and "id" in data),
            "body_sha256": sha256(body),
            "json_sha256": sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()),
        }
        return row, data

    for window, bbox in windows.items():
        path = "/api/poi?" + urlencode({"bbox": ",".join(map(str, bbox))})
        result, payload = execute("raw", path)
        if result["status"] != 200 or not result["record_count"]:
            raise RuntimeError(f"{window}: failed to discover a detail target: {result}")
        time.sleep(PAIR_INTERVAL)
        identity = payload["features"][0]["id"]
        yield window, "viewport_200", bbox, path, execute
        yield window, "detail_join", identity, "/api/poi/" + identity, execute


