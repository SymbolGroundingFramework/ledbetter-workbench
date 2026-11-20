param(
    [string]$Root = (Split-Path -Parent $PSScriptRoot),
    [string]$Out = "runs\atlas_case",
    [string]$AdminPassword = "atlas-demo"
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false
$Root = (Resolve-Path $Root).Path
$Out = Join-Path $Root $Out
$Db = Join-Path $Out "studio.db"
$Results = Join-Path $Out "out"
$Dist = Join-Path $Out "dist"

New-Item -ItemType Directory -Force -Path $Out, $Results, $Dist | Out-Null
$env:PYTHONPATH = Join-Path $Root "src"

function Invoke-Lb {
    param([string[]]$CliArgs)
    & py -3.12 -m ledbetter --db $Db @CliArgs
    if ($LASTEXITCODE -ne 0) {
        throw "lb $($CliArgs -join ' ') failed with exit $LASTEXITCODE"
    }
}

Write-Host "Atlas job: $Out"
Invoke-Lb @("ingest", (Join-Path $Root "corpus\atlas"))
Invoke-Lb @("discover", "--out", $Results)
Invoke-Lb @("profile", "--source-db", (Join-Path $Root "corpus\atlas\atlas.db"), "--out", $Results)

$Syn = "C:\synapedia\synapedia.db"
if (Test-Path $Syn) {
    Invoke-Lb @("lexicon", "--synapedia", $Syn, "--namespace", "atlas", "--out", $Results)
} else {
    Invoke-Lb @("lexicon", "--namespace", "atlas", "--out", $Results)
}

Invoke-Lb @("similar", "--threshold", "0.65", "--out", $Results)
Invoke-Lb @("report", "--out", $Results)
Invoke-Lb @("export", "--out", $Dist)
Invoke-Lb @("validate",
    "--shapes", (Join-Path $Dist "shapes.ttl"),
    "--data", (Join-Path $Dist "ontology-candidate.ttl"),
    "--out", $Dist)

$existing = (& py -3.12 -m ledbetter --db $Db user list 2>$null | Out-String)
if ($existing -notmatch "admin") {
    Invoke-Lb @("user", "add", "admin", "--role", "admin", "--password", $AdminPassword)
    Write-Host "Web login: admin / $AdminPassword  (change this before sharing)"
}

& py -3.12 (Join-Path $Root "jobs\atlas_summary.py") $Db (Join-Path $Out "metrics.json")

Write-Host ""
Write-Host "Done. Inspect:"
Write-Host "  $Out\SUMMARY.md"
Write-Host "  $Results\profile.md"
Write-Host "  $Results\lexicon.md"
Write-Host "  $Results\similarity.md"
Write-Host "  $Results\register.yaml"
Write-Host "  $Dist\"
