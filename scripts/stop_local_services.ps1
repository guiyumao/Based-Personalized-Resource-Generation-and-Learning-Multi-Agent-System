param(
    [switch]$IncludeFrontend
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$ports = 8001, 8002, 8003, 8004, 8005, 8006, 8007
if ($IncludeFrontend) { $ports += 5175 }

$stopped = 0
foreach ($port in $ports) {
    $listeners = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($owner in ($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
        if (-not $owner) { continue }
        Write-Host "Stopping process $owner on port $port (with children)..."
        & taskkill /PID $owner /T /F 2>$null | Out-Null
        $stopped++
    }
}

$workerPattern = 'services\.agent_service\.app\.services\.(assistant_worker|path_worker|knowledge_worker)'
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match $workerPattern } |
    ForEach-Object {
        Write-Host "Stopping worker $($_.ProcessId)..."
        & taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null
        $stopped++
    }

Start-Sleep -Seconds 2
$stillListening = @(foreach ($port in $ports) {
    Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
})
if ($stillListening.Count) {
    Write-Host "Ports still held after stopping. Killing leftover python children that inherited a socket..."
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'multiprocessing' -or $_.CommandLine -match 'services\.(agent|user|resource|evaluation|teacher|system)_service' } |
        ForEach-Object {
            & taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null
            $stopped++
        }
    Start-Sleep -Seconds 2
}

$stillListening = @(foreach ($port in $ports) {
    Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
})
if ($stillListening.Count) {
    Write-Host "Some ports are still in use:"
    $stillListening | Select-Object LocalPort, OwningProcess | Format-Table -AutoSize
    exit 1
}

Write-Host "Stopped $stopped process(es). All local ports are free."
