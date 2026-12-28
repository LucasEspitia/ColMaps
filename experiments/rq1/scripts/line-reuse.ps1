# Run from the repository root. Only committed snapshots are read.
$ErrorActionPreference = 'Stop'
$refs = @{
    W = '1a2b9d06a9065a1f7728083e84626fe9e8d40381'
    A = '2ef6988c69f346ccd6a1368ac3318f61a927ff40'
    B = 'ecae2f27dc266e92a94ebb1691e37aa77eaafe84'
}

# Follow inventory.mjs for both snapshots. Count physical lines, including blanks.
function Test-Rq1Source([string]$Path) {
    return $Path -cmatch '\.(ts|html|css)$' -and
        $Path -cnotmatch '(\.spec|\.server|\.dev)\.ts$|/server\.ts$'
}

$lines = @{}
foreach ($key in $refs.Keys) {
    $counts = git grep -c '^' $refs[$key] -- frontend/src
    if ($LASTEXITCODE -ne 0) { throw "Cannot count $key" }
    $lines[$key] = 0
    foreach ($row in $counts) {
        $rev, $path, $count = $row.Split(':')
        if (Test-Rq1Source $path) { $lines[$key] += [int]$count }
    }
}

foreach ($pair in 'WA','WB','AB') {
    $from = $pair.Substring(0,1)
    $to = $pair.Substring(1)
    $changes = git diff --no-renames --diff-algorithm=myers --numstat $refs[$from] $refs[$to] -- frontend/src
    if ($LASTEXITCODE -ne 0) { throw "Cannot compare $pair" }
    $added = $deleted = 0
    foreach ($row in $changes) {
        $plus, $minus, $path = $row.Split("`t")
        if (Test-Rq1Source $path) {
            $added += [int]$plus
            $deleted += [int]$minus
        }
    }
    $shared = $lines[$from] - $deleted
    if ($shared + $added -ne $lines[$to]) { throw "Inconsistent totals for $pair" }
    [pscustomobject]@{
        Pair = "$from -> $to"
        Source = $lines[$from]
        Target = $lines[$to]
        Added = $added
        Deleted = $deleted
        Shared = $shared
        SourceRetainedPct = [math]::Round(100 * $shared / $lines[$from], 6)
        TargetReusedPct = [math]::Round(100 * $shared / $lines[$to], 6)
    }
}
