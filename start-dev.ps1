$ErrorActionPreference = "Stop"

# PowerShell 5.1 renders UTF-8 output from child processes as mojibake unless
# the console decoder is set explicitly (matches the child startup script).
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$scriptPath = Join-Path $root "scripts\start_local_services.ps1"

if (-not (Test-Path $scriptPath)) {
    throw "Cannot find startup script: $scriptPath"
}

# The live local data lives in the restored runtime database. Without this the
# one-click start boots against the stale root learning_system.db: it keeps the
# schema and some rows, but has no classrooms, model ledger or assistant tasks,
# so the UI loads while teaching workflows fail. start-restored-runtime.ps1
# already sets DATABASE_URL; this only fills gaps and the child script enforces it.
$runtimeDb = Join-Path $root "artifacts\local-start-20261019\runtime.sqlite"
if (-not $env:DATABASE_URL -and (Test-Path $runtimeDb)) {
    $env:DATABASE_URL = "sqlite+pysqlite:///" + $runtimeDb.Replace('\', '/')
    if (-not $env:ASSISTANT_TASK_EXECUTION_MODE) { $env:ASSISTANT_TASK_EXECUTION_MODE = "worker" }
    if (-not $env:LLM_PREWARM_ENABLED) { $env:LLM_PREWARM_ENABLED = "false" }
    if (-not $env:GRAPH_LLM_ENRICH_ENABLED) { $env:GRAPH_LLM_ENRICH_ENABLED = "false" }
    Write-Host "Using runtime database: $runtimeDb"
}

Write-Host "Launching local services with one command..."
& powershell -NoProfile -ExecutionPolicy Bypass -File $scriptPath
# Propagate the child's status so start-dev.bat / CI can detect a failed preflight.
exit $LASTEXITCODE
