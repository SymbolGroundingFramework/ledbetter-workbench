param(
    [string]$Root = (Split-Path -Parent $PSScriptRoot),
    [int]$Port = 8765,
    [switch]$Restart,
    [switch]$Demo
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path $Root).Path
$Exe = Join-Path $Root "dist\lb\lb.exe"
$Db = Join-Path $Root "runs\atlas_case\studio.db"
$RunDir = Join-Path $Root "runs\atlas_case"
$Log = Join-Path $RunDir "serve.log"
$Err = Join-Path $RunDir "serve.err.log"
$PidFile = Join-Path $RunDir "serve.pid"

New-Item -ItemType Directory -Force -Path $RunDir | Out-Null

$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    if (-not $Restart) {
        Write-Host "Already listening on http://127.0.0.1:$Port/"
        exit 0
    }
    $existing | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 500
}

$extra = @()
if ($Demo) { $extra = @("--demo") }
$proc = Start-Process -FilePath $Exe `
    -ArgumentList (@("--db", $Db, "serve", "--host", "127.0.0.1", "--port", "$Port",
                    "--out", (Join-Path $RunDir "out"),
                    "--dist", (Join-Path $RunDir "dist")) + $extra) `
    -WorkingDirectory $Root `
    -WindowStyle Hidden `
    -RedirectStandardOutput $Log `
    -RedirectStandardError $Err `
    -PassThru

$proc.Id | Set-Content $PidFile
Write-Host "Started lb serve (PID $($proc.Id))"

for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $r = Invoke-WebRequest "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) {
            Write-Host "Live: http://127.0.0.1:$Port/"
            Write-Host "Log:  $Log"
            exit 0
        }
    } catch { }
}
Write-Host "Server did not answer. See $Err"
exit 1
