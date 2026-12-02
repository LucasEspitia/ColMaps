param(
    [Parameter(Mandatory = $true)]
    [string]$Measurements
)

$measurementPath = (Resolve-Path -LiteralPath $Measurements).Path
$series = Get-Content -LiteralPath $measurementPath -Raw | ConvertFrom-Json
if (-not $series.finished_utc) {
    throw 'Wait for the series to finish before collecting host events.'
}

$provider = 'Microsoft-Windows-Kernel-Power'
$filter = @{
    LogName = 'System'
    ProviderName = $provider
    Id = 42, 107, 506, 507
    StartTime = [DateTimeOffset]::Parse($series.started_utc).LocalDateTime
    EndTime = [DateTimeOffset]::Parse($series.finished_utc).LocalDateTime
}

try {
    $events = @(Get-WinEvent -FilterHashtable $filter -ErrorAction Stop |
        Sort-Object TimeCreated |
        ForEach-Object {
            [ordered]@{
                utc = $_.TimeCreated.ToUniversalTime().ToString('o')
                id = $_.Id
                record_id = $_.RecordId
                event = ($_.Message -split '\r?\n')[0].Trim()
            }
        })
} catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') { throw }
    $events = @()
}

[ordered]@{
    source = "Windows System event log, $provider"
    from_utc = $series.started_utc
    through_utc = $series.finished_utc
    events = $events
} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (
    Join-Path (Split-Path $measurementPath) 'environment-events.json'
) -Encoding UTF8
