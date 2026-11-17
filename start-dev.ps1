$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$scriptPath = Join-Path $root "scripts\start_local_services.ps1"

if (-not (Test-Path $scriptPath)) {
    throw "Cannot find startup script: $scriptPath"
}

# The live local data lives in the restored runtime database. Without this the
# one-click start silently boots against the stale root learning_system.db,
# which lacks the newer tables, so the UI loads but data calls fail.
# start-restored-runtime.ps1 already sets DATABASE_URL, so this only fills gaps.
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
