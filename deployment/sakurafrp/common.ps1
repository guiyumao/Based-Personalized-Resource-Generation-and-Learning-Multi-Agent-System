$DeployRoot = $PSScriptRoot
$ProjectRoot = (Resolve-Path (Join-Path $DeployRoot '..\..')).Path
# 开机任务经 C:\learning-system junction 进入；若不规范化，SHA256 会算出另一个
# ProjectTag，导致 runtime 目录分裂、网关归属误判为"非本部署"。统一解析为真实路径。
$rootItem = Get-Item -LiteralPath $ProjectRoot -Force -ErrorAction SilentlyContinue
if ($rootItem -and $rootItem.LinkType -and $rootItem.Target) {
    $ProjectRoot = @($rootItem.Target)[0]
}
$sha = [System.Security.Cryptography.SHA256]::Create()
try { $digest = $sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($ProjectRoot)) } finally { $sha.Dispose() }
$ProjectTag = [BitConverter]::ToString($digest[0..5]).Replace('-', '').ToLowerInvariant()
# nginx/Windows uses ANSI filesystem paths; a Chinese project directory cannot
# be its prefix. Keep generated files under a short local ASCII path instead.
$RuntimeRoot = Join-Path $env:LOCALAPPDATA "learning-sakurafrp\$ProjectTag"
$NginxExe = ''
$PythonExe = 'python'
$DeploymentDatabasePath = ''
$userConfig = Join-Path $DeployRoot 'config.ps1'
if (Test-Path -LiteralPath $userConfig) { . $userConfig }

$Services = @(
    @{ Name = 'user-service'; Segment = 'user'; Port = 8001; App = 'services.user_service.app.main:app' },
    @{ Name = 'agent-service'; Segment = 'agent'; Port = 8002; App = 'services.agent_service.app.main:app' },
    @{ Name = 'resource-service'; Segment = 'resource'; Port = 8003; App = 'services.resource_service.app.main:app' },
    @{ Name = 'evaluation-service'; Segment = 'evaluation'; Port = 8004; App = 'services.evaluation_service.app.main:app' },
    @{ Name = 'teacher-service'; Segment = 'teacher'; Port = 8005; App = 'services.teacher_service.app.main:app' },
    @{ Name = 'system-service'; Segment = 'system'; Port = 8006; App = 'services.system_service.app.main:app' }
)

function Initialize-DeploymentDatabase {
    if (-not [string]::IsNullOrWhiteSpace($DeploymentDatabasePath)) {
        if (-not [System.IO.Path]::IsPathRooted($DeploymentDatabasePath)) {
            throw 'DeploymentDatabasePath must be an absolute path in config.ps1.'
        }
        $database = Get-Item -LiteralPath $DeploymentDatabasePath -ErrorAction SilentlyContinue
        if (-not $database -or $database -isnot [System.IO.FileInfo]) {
            throw 'DeploymentDatabasePath must refer to an existing SQLite file.'
        }
        $env:DATABASE_URL = 'sqlite+pysqlite:///' + $database.FullName.Replace('\', '/')
    } elseif ([string]::IsNullOrWhiteSpace($env:DATABASE_URL)) {
        throw 'Set DeploymentDatabasePath in config.ps1 or provide DATABASE_URL before starting SakuraFrp.'
    }

    $check = @'
import os
from pathlib import Path
from sqlalchemy.engine import make_url

try:
    url = make_url(os.environ["DATABASE_URL"])
    if url.get_backend_name() == "sqlite":
        path = Path(url.database or "")
        if not path.is_absolute() or url.query.get("uri") or not path.is_file():
            raise ValueError
        with path.open("rb") as db:
            if db.read(16) != b"SQLite format 3\x00":
                raise ValueError
    elif url.get_backend_name() != "postgresql" or not url.database:
        raise ValueError
except Exception:
    raise SystemExit(1)
'@
    $check | & (Get-PythonExe) -
    if ($LASTEXITCODE -ne 0) {
        throw 'DATABASE_URL must name an existing SQLite database by absolute path or a PostgreSQL database.'
    }
}

function Get-NginxExe {
    $candidate = if ($env:NGINX_EXE) { $env:NGINX_EXE } elseif ($NginxExe) { $NginxExe } else { (Get-Command nginx.exe -ErrorAction SilentlyContinue).Source }
    if (-not $candidate -or -not (Test-Path -LiteralPath $candidate)) {
        throw '未找到 nginx.exe。请从 nginx.org 下载 Windows 版，在 config.ps1 设置 $NginxExe。'
    }
    return (Resolve-Path -LiteralPath $candidate).Path
}

function Get-PythonExe {
    $candidate = (Get-Command $PythonExe -ErrorAction SilentlyContinue).Source
    if (-not $candidate) { throw "未找到 Python: $PythonExe" }
    return $candidate
}

function Get-NginxPrefix { return ($RuntimeRoot.Replace('\', '/') + '/') }

function Initialize-Runtime {
    $nginx = Get-NginxExe
    $mime = Join-Path (Split-Path -Parent $nginx) 'conf\mime.types'
    if (-not (Test-Path -LiteralPath $mime)) { throw "缺少 Nginx mime.types: $mime" }
    $dist = Join-Path $RuntimeRoot 'frontend-build'
    if (-not (Test-Path -LiteralPath (Join-Path $dist 'index.html'))) { throw '前端尚未构建。先运行 build.ps1。' }
    foreach ($folder in @('conf', 'html', 'logs', 'temp')) { New-Item -ItemType Directory -Path (Join-Path $RuntimeRoot $folder) -Force | Out-Null }
    Copy-Item -LiteralPath (Join-Path $DeployRoot 'nginx.conf') -Destination (Join-Path $RuntimeRoot 'conf\nginx.conf') -Force
    Copy-Item -LiteralPath (Join-Path $DeployRoot 'proxy-common.conf') -Destination (Join-Path $RuntimeRoot 'conf\proxy-common.conf') -Force
    Copy-Item -LiteralPath $mime -Destination (Join-Path $RuntimeRoot 'conf\mime.types') -Force
    $html = Join-Path $RuntimeRoot 'html'
    Get-ChildItem -LiteralPath $dist -Force | Where-Object Name -ne 'index.html' | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $html -Recurse -Force
    }
    $index = Join-Path $html 'index.html'
    $pendingIndex = Join-Path $html ".index-$PID.tmp"
    Copy-Item -LiteralPath (Join-Path $dist 'index.html') -Destination $pendingIndex -Force
    if (Test-Path -LiteralPath $index) {
        [IO.File]::Replace($pendingIndex, $index, [NullString]::Value)
    } else {
        [IO.File]::Move($pendingIndex, $index)
    }
    return $nginx
}

function Test-ServiceHealth($service, [switch]$ThroughGateway) {
    $url = if ($ThroughGateway) { "http://127.0.0.1/api/$($service.Segment)/health" } else { "http://127.0.0.1:$($service.Port)/health" }
    try {
        $result = Invoke-RestMethod -Uri $url -TimeoutSec 5
        return ($result.status -eq 'ok' -and $result.service -eq $service.Name)
    } catch { return $false }
}

function Get-ManagedState {
    $path = Join-Path $RuntimeRoot 'processes.json'
    if (Test-Path -LiteralPath $path) {
        $state = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
        if (-not $state.PSObject.Properties['workers']) {
            $state | Add-Member -NotePropertyName workers -NotePropertyValue @()
        }
        return $state
    }
    return [pscustomobject]@{ services = @(); workers = @(); nginxPid = $null }
}

function Register-DeploymentService($State, $Service, $Process) {
    $entry = [pscustomobject]@{
        name = $Service.Name
        app = $Service.App
        pid = $Process.Id
        startedTicks = [string]$Process.StartTime.ToUniversalTime().Ticks
    }
    $State.services = @($State.services | Where-Object { $_ -and $_.name -ne $Service.Name }) + @($entry)
    Save-ManagedState $State
}

function Test-ManagedServiceListener($Service, $State, $Listener, $Owner, $Process) {
    if (-not $Owner -or -not $Process -or $Process.Id -ne $Listener.OwningProcess -or
        $Owner.ProcessId -ne $Listener.OwningProcess) { return $false }

    $entry = $State.services | Where-Object {
        $_.name -eq $Service.Name -and $_.app -eq $Service.App -and $_.pid -eq $Process.Id
    } | Select-Object -First 1
    if (-not $entry -or -not $entry.startedTicks -or
        [string]$Process.StartTime.ToUniversalTime().Ticks -ne $entry.startedTicks) { return $false }

    $app = [regex]::Escape($Service.App)
    $commandPattern = '(?:^|\s)-m\s+uvicorn\s+' + $app + '(?:\s|$)'
    return ($Owner.CommandLine -match $commandPattern)
}

function Get-WorkerCommandPattern([string]$Module) {
    return '(?:^|\s)-m\s+' + [regex]::Escape($Module) + '(?:\s|$)'
}

function Get-RunningWorker([string]$Module) {
    $pattern = Get-WorkerCommandPattern $Module
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match $pattern }
}

function Get-DeploymentWorkerModules([string]$Python) {
    # 常驻后台任务消费者：退出后队列会静默堆积，因此守护脚本也要巡检它们。
    $mode = (& $Python -c 'from common.config import get_settings; print(get_settings().assistant_task_execution_mode)').Trim()
    if ($LASTEXITCODE -ne 0) { throw '无法读取助手任务运行模式。' }
    $prefix = 'services.agent_service.app.services.'
    $supportWorker = if ($mode -eq 'worker') { 'assistant_worker' } else { 'knowledge_worker' }
    return @(($prefix + 'path_worker'), ($prefix + $supportWorker))
}

function Start-DeploymentWorkers([string]$Python, $State) {
    $prefix = 'services.agent_service.app.services.'
    foreach ($module in (Get-DeploymentWorkerModules $Python)) {
        $name = $module.Substring($prefix.Length)
        $existing = @(Get-RunningWorker $module)
        if ($name -eq 'knowledge_worker' -and -not $existing.Count) {
            $existing = @(Get-RunningWorker ($prefix + 'assistant_worker'))
        }
        if ($existing.Count) {
            Write-Host "$name 已有运行进程。"
            continue
        }
        $stdout = Join-Path $RuntimeRoot "logs/$name.stdout.log"
        $stderr = Join-Path $RuntimeRoot "logs/$name.stderr.log"
        $arguments = @('-m', $module)
        if ($name -eq 'assistant_worker') { $arguments += '--skip-schema-bootstrap' }
        $process = Start-Process -FilePath $Python -ArgumentList $arguments -WorkingDirectory $ProjectRoot -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
        $State.workers = @($State.workers | Where-Object module -ne $module) + @(
            [pscustomobject]@{
                module = $module
                pid = $process.Id
                started = $process.StartTime.ToUniversalTime().ToString('o')
            }
        )
        Save-ManagedState $State
        Start-Sleep -Seconds 2
        if ($process.HasExited) { throw "$name 启动失败，请查看 $stderr" }
        Write-Host "$name 已启动。"
    }
}

function Save-ManagedState($state) {
    $state | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $RuntimeRoot 'processes.json') -Encoding UTF8
}
