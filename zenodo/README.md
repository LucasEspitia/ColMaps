# ColMaps reproducibility archive

Run PowerShell from the repository root with Python 3.11+, Node.js 24,
PowerShell and Git on PATH. Use a full Git clone with the historical RQ1
and RQ3 scenario commits available locally. A shallow or single-branch
checkout may lack the scenario heads listed in
`experiments/rq3-ci/results/scenarios.json`. No PBF import, database,
browser, CI run or network connection is needed for the build.
Keep private evidence, recovery indexes and security reports outside the release.

## Generate individual releases

Run each command independently from the repository root.

```powershell
python -IB zenodo/scripts/sanitize-artifacts.py --rq1
python -IB zenodo/scripts/sanitize-artifacts.py --rq2
python -IB zenodo/scripts/sanitize-artifacts.py --rq3
python -IB zenodo/scripts/sanitize-artifacts.py --rq3-heldout
```

Outputs under `zenodo/public/` are `ColMaps-RQ1.zip`, `ColMaps-RQ2.zip`,
`ColMaps-RQ3.zip` (S0–S4) and `ColMaps-RQ3-Heldout.zip` (S5–S7).
Each command verifies the ZIP and produces a matching `.zip.sha256`.
Repeating a command checks an existing release and refuses to overwrite
different bytes. RQ2 references the separate geographic deposit.

Held-out regeneration requires the local freeze and clarification commits
(`2819904` and `a25e897`), their checked-out protocol files and the private review tree under
`experiments/rq3-ci/heldout/.local/review/`, including raw observations,
preparation and `collection-20261230T043606036185`. The exporter pins
its manifest digest and runs the bundled analysis after extraction.
The public ZIP alone supports offline analysis with `python -IB analyze.py`.

Scan each resulting ZIP before sharing.

```powershell
Get-ChildItem zenodo/public -Filter 'ColMaps-RQ*.zip' | ForEach-Object {
    gitleaks dir $_.FullName --max-archive-depth 2 --redact=100
    if ($LASTEXITCODE) { throw "Review the scan before release" }
}
```

## Generate and verify the combined RQ1–RQ3 archive (excludes held-out)

For an existing ZIP, skip generation and run the verification commands.
The exporter refuses to overwrite an existing release. To rebuild, first
move the previous ZIP to a separate private location.

```powershell
python -IB zenodo/scripts/sanitize-artifacts.py
if ($LASTEXITCODE -ne 0) { throw "Export failed" }
```

```powershell
$zip = "zenodo/public/ColMaps-statistics.zip"
python -IB experiments/rq3-ci/results/archive.py verify $zip
if ($LASTEXITCODE -ne 0) { throw "Archive verification failed" }
Get-FileHash -Algorithm SHA256 $zip
python -m zipfile -l $zip
```

Save the external ZIP hash separately. The internal SHA256SUMS covers the
17 result JSON files, DATA_MANIFEST.json, README.md and INVENTORY.tsv.
The verifier checks member names and contents against that list. Authenticity
requires a trusted copy of the external digest.

## Coverage

DATA_MANIFEST.json maps each generated result file to repository-relative
inputs. The archive README explains units, pair selection and calculations.
The exporter uses explicit field lists, constrained identifiers and numeric
measurements. It omits free-form logs, private endpoints, credentials,
runner identifiers, screenshots, traces and exact timestamps.

| Area | Evidence and checks |
|---|---|
| RQ1 | Pinned W/A/B revisions, anonymous per-file observations, browser cases and Android relay responses. Runs `line-reuse.ps1` locally against Git and checks totals against the file-level inventory. |
| RQ2 imports | Separate single import and four paired rounds, storage, table and index sizes, equivalence counts, preprocessing, software and settings. Calls `rq2.reproduce_import_table.calculate` and checks archived statistics. |
| RQ2 queries | SQL and HTTP samples, payload hashes, region bounds, detail identities, plan counters, index follow-ups and cache blocks. Full SQL expressions and server metadata stay private. |
| RQ2 rendering | Recorded measurements and statistics. Uses the existing canonical serializer to verify all 750 fixture digests. |
| RQ3 | Attempts, exclusions, detectors, relative job and step timings, browser results, scenario commits and thresholds. Compares the configuration and fixtures across scenario heads. Runs `analyse.mjs` on temporary copies and checks statistics and four tables. This mode skips inspection of raw CI ZIPs, reports and traces. |

### Limits and discrepancies

- RQ1 primary W to B target reuse is 5,368 / 5,734 = 93.617021%, or 93.62%.
  Source retention is 5,368 / 5,388 = 99.628805%. The pinned scripts include
  the four unchanged lines generated in `colombia-label-area.ts`.
  The supplementary `excludingGenerated` calculation removes that file
  and yields 5,364 / 5,730 = 93.61%. The original rows and totals remain
  available in `rq1/reuse.json` alongside the supplementary calculation.
- The separate geographic deposit is referenced by filename, byte count and
  SHA-256 in `rq2/geography.json`. The DOI is null pending verification.
  The filtered benchmark input differs in bytes from the earlier PBF.
  Recorded OPL digests match. No geography files are bundled.
- Some RQ2 manifests record dirty working trees. Recorded revisions identify
  HEAD only. Missing per-run revisions are not inferred from nearby runs.
  Equivalence counts do not replace the two underlying databases.
- RQ3 checkout hashes identify recorded CI merges. Configuration comparisons
  use the available scenario heads. Job labels are normalized. The two
  invalid pairs remain in the data with their exclusion reason.
- The exporter checks repository evidence. Compare the final manuscript
  against the results before claiming complete coverage.

## Install Gitleaks

With Docker Desktop running in Linux container mode, install the
[official Gitleaks image](https://github.com/gitleaks/gitleaks) and pin its
digest for this session. Record the digest and version with your private review.

```powershell
docker pull ghcr.io/gitleaks/gitleaks:latest
$image = docker image inspect ghcr.io/gitleaks/gitleaks:latest --format '{{index .RepoDigests 0}}'
docker run --rm $image version
```

## Review the inputs

Keep reports outside the release. Run each command separately and check
`$LASTEXITCODE` immediately. Zero means no findings under the selected rules,
10 indicates findings to review, and other failures require investigation.
Redaction can leave filenames, author details and other metadata in reports.

```powershell
$reports = Join-Path $env:TEMP ("colmaps-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $reports
$mounts = @('--rm', '--network=none', '-v', "${PWD}:/src:ro", '-v', "${reports}:/reports")
docker run @mounts $image git /src --log-opts=--all --redact=100 --exit-code=10 --report-format=json --report-path=/reports/history.json
docker run @mounts $image dir /src/experiments --max-archive-depth=5 --redact=100 --exit-code=10 --report-format=json --report-path=/reports/experiments.json
```

Review matches privately. If a real credential is found, arrange revocation
or rotation. Keep the original records intact. A clean scan cannot establish
that personal information or deployment details are absent.

## Review the release

After setting up the image and mounts above, run the following command.

```powershell
docker run @mounts $image dir /src/zenodo/public --max-archive-depth=5 --redact=100 --exit-code=10 --report-format=json --report-path=/reports/release.json
```

Inspect the archive contents and scanner findings before release.
Select only the reviewed ZIPs and their corresponding checksums.
Do not distribute the whole Zenodo directory or the private preservation ZIP.
