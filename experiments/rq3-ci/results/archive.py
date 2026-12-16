"""Package the frozen RQ3 evidence and verify every archived byte."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import zipfile

SECRET = re.compile(rb"gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|"
                    rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|"
                    rb"(?:AKIA|ASIA)[A-Z0-9]{16}")
DENIED = {".env", "node_modules", ".git", "__pycache__"}
OFFICIAL_FILES = (
    "analyse-official.mjs", "analysis.json", "attempt-evidence.json",
    "excluded-setup.json", "freeze.json", "isolation.json", "manifest.json",
    "pairs.json", "PROTOCOL.md", "RESULTS.md", "S1.patch", "S2.patch", "S3.patch",
    "S4.patch", "sampling-complete.json", "scenarios.json", "submissions.json",
    "verification.json", "verify-official.mjs", "run-official.ps1", "resume-official.ps1",
)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def verify(path):
    with zipfile.ZipFile(path) as package:
        records = package.read("SHA256SUMS").decode().splitlines()
        checks = dict(line.split("  ", 1)[::-1] for line in records)
        actual = package.namelist()
        assert len(actual) == len(set(actual))
        assert set(actual) == set(checks) | {"SHA256SUMS"}
        for name, expected in checks.items():
            if sha(package.read(name)) != expected:
                raise ValueError(f"Checksum mismatch: {name}")
    print(f"Verified {len(checks)} files, archive SHA-256 {file_sha(path)}")

def scan(name, data):
    for part in name.replace("\\", "/").split("/"):
        if part.lower() in DENIED or part.lower().startswith(".env."):
            raise ValueError(f"Excluded filename: {name}")
    if SECRET.search(data):
        raise ValueError(f"Credential pattern: {name}")
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as nested:
            for entry in nested.infolist():
                if not entry.is_dir():
                    scan(name + "/" + entry.filename, nested.read(entry))

def build(args):
    sources = {}

    def add_tree(root, prefix):
        for item in root.rglob("*"):
            if item.is_file():
                rel = item.relative_to(root).as_posix()
                sources[f"{prefix}/{rel}"] = item

    for name in OFFICIAL_FILES:
        sources["official/" + name] = args.official / name
    for name in ("raw", "dataset"):
        add_tree(args.official / name, "official/" + name)
    add_tree(args.results, "results")
    for receipt in ("ARCHIVE.md", "EVIDENCE-SHA256SUMS", "EVIDENCE-INVENTORY.tsv"):
        sources.pop("results/" + receipt, None)
    for name in ("PROTOCOL.md", "collect-results.mjs", "QUALIFICATION-4B1.md"):
        sources["protocol/" + name] = args.protocol / name
    pilot = args.official.parent
    sources["pilot-qualification/QUALIFICATION.md"] = pilot / "phase4b/QUALIFICATION.md"
    for name in ("s3-local-ax.json", "s3-local-audit-diagnostic.json", "original-s4-waterfall.csv"):
        sources["pilot-qualification/" + name] = pilot / "phase4b1" / name

    instructions = """# RQ3 portable evidence
Extract the ZIP and run `python results/archive.py verify /path/to/archive.zip`.
Use Node.js 24 and run `node results/analyse.mjs results official` from the extracted root.
This validates raw evidence and recalculates the tables from the original collected data.
The frozen protocol and original collector are in protocol/. Pilot qualification is separate.
Original bytes are preserved under official/. Treat the ZIP as the preservation copy.
"""
    checks = []
    inventory = ["sha256\tbytes\tpath"]
    with zipfile.ZipFile(args.archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        def add(name, data):
            scan(name, data)
            digest = sha(data)
            checks.append(digest + "  " + name)
            inventory.append(f"{digest}\t{len(data)}\t{name}")
            package.writestr(name, data)

        add("README.md", instructions.encode())
        for name, source in sorted(sources.items()):
            add(name, source.read_bytes())
        add("INVENTORY.tsv", ("\n".join(inventory) + "\n").encode())
        package.writestr("SHA256SUMS", "\n".join(checks) + "\n")
    verify(args.archive)

parser = argparse.ArgumentParser()
parser.add_argument("operation", choices=["build", "verify"])
parser.add_argument("archive", type=Path)
parser.add_argument("--official", type=Path)
parser.add_argument("--results", type=Path)
parser.add_argument("--protocol", type=Path)
arguments = parser.parse_args()
if arguments.operation == "build":
    build(arguments)
else:
    verify(arguments.archive)
