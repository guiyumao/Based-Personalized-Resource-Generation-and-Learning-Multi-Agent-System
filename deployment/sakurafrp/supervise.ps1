<#
.SYNOPSIS
    服务自愈守护：修复“上线后多个端口显示不可用”的启动竞态与进程退出问题。
.DESCRIPTION
    根因一（启动竞态）：/api/agent/* 经 Nginx auth_request -> 8001/users/me。
    若 Nginx 在 8001 就绪前开始转发，所有 agent 接口返回 502。
    根因二（进程退出）：服务进程随父会话结束被回收，端口随之消失。
    本脚本：
      - 单轮模式：确认 6 个服务全部 /health 就绪后，才启动/重载 Nginx；
        并对已挂掉或假死的服务按原端口重启（幂等，健康的不动）；
        同时巡检后台任务 Worker（path_worker 与 knowledge/assistant_worker），
        进程消失即按原模块拉起，避免任务队列静默堆积。
      - -Watch 模式：常驻巡检，任一服务或 Worker 掉线即自动拉起，Nginx 始终最后保障。
    注意：本文件必须是 UTF-8 with BOM，否则 Windows PowerShell 5.1 会把
    中文注释误解码成 GBK 并导致脚本解析失败。
.PARAMETER Watch
    持续守护模式。省略则只做一轮修复后退出（适合开机/手动调用）。
.PARAMETER IntervalSeconds
    Watch 模式的巡检间隔，默认 15 秒。
.PARAMETER StartWorkers
    兼容既有计划任务的旧参数。Worker 现已默认纳入巡检，此开关无额外作用。
.PARAMETER SkipWorkers
    显式退出 Worker 巡检（只守护 HTTP 服务）。仅在排查 Worker 问题时使用。
.EXAMPLE
    .\supervise.ps1                 # 单轮：修复并确认所有端口健康
    .\supervise.ps1 -Watch          # 常驻守护：自动拉起挂掉的服务与 Worker
#>
param(
    [switch]$Watch,
    [int]$IntervalSeconds = 15,
    [switch]$StartWorkers,
    [switch]$SkipWorkers,
    [switch]$ValidateConfiguration
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Initialize-DeploymentDatabase

# 代理环境变量大小写重复会让 Start-Process 抛 ArgumentException；统一清掉。
# 用 .NET API 而不是 Remove-Item env:，避免被宿主安全策略拦截。
foreach ($name in @('HTTP_PROXY','http_proxy','HTTPS_PROXY','https_proxy','ALL_PROXY','all_proxy')) {
    [System.Environment]::SetEnvironmentVariable($name, $null, 'Process')
}

$python = Get-PythonExe
# Worker 默认纳入巡检：它们没有 HTTP 端口，只能靠进程存活判断。
$workerModules = @()
if (-not $SkipWorkers) { $workerModules = @(Get-DeploymentWorkerModules $python) }
# 守护脚本只负责进程存活与网关时序，不重建前端（那是 build.ps1/start.ps1 的职责）。
# 调用 Initialize-Runtime 会因 frontend-build 源目录被清理而误判并退出。
$nginx = Get-NginxExe
if (-not (Test-Path -LiteralPath (Join-Path $RuntimeRoot 'html/index.html') -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $RuntimeRoot 'conf/nginx.conf') -PathType Leaf)) {
    throw 'The deployed frontend and Nginx configuration must exist before starting the supervisor.'
}
if ($ValidateConfiguration) {
    & $nginx -t -p (Get-NginxPrefix) -c 'conf/nginx.conf'
    if ($LASTEXITCODE -ne 0) { throw 'Nginx configuration validation failed.' }
    Write-Host 'Database, deployed frontend, and Nginx configuration passed preflight.'
    exit 0
}
New-Item -ItemType Directory -Path (Join-Path $RuntimeRoot 'logs') -Force | Out-Null
$logPath = Join-Path $RuntimeRoot 'logs\supervisor.log'

function Write-SupervisorLog([string]$Message) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    try { Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8 } catch { }
}

# 单实例保护：避免计划任务重复触发时开出多个守护进程互相重启服务。
$createdNew = $false
$script:SupervisorMutex = New-Object System.Threading.Mutex($true, 'LearningSystemSupervisorSingleton', [ref]$createdNew)
if (-not $createdNew) {
    Write-SupervisorLog '已有守护进程在运行，本次退出。'
    $script:SupervisorMutex.Dispose()
    exit 0
}

function Test-ServiceHealthStable($service) {
    if (Test-ServiceHealth $service) { return $true }
    Start-Sleep -Milliseconds 800
    return (Test-ServiceHealth $service)
}

function Restart-Service-IfDown($service) {
    if (Test-ServiceHealthStable $service) { return $false }
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $service.Port -ErrorAction SilentlyContinue)
    $state = Get-ManagedState
    if ($listeners.Count) {
        $listener = $listeners[0]
        if (@($listeners.OwningProcess | Select-Object -Unique).Count -ne 1) {
            throw "$($service.Port) has multiple listeners. Restart refused."
        }
        $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
        $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
        if (-not (Test-ManagedServiceListener $service $state $listener $owner $process)) {
            throw "$($service.Port) is occupied by an unverified process. Restart refused."
        }
        Write-SupervisorLog "$($service.Name) health check failed. Restarting verified PID $($process.Id)."
        Stop-Process -InputObject $process -Force -ErrorAction Stop
        Wait-Process -InputObject $process -Timeout 5 -ErrorAction Stop
    }
    $out = Join-Path $RuntimeRoot "logs\$($service.Segment).stdout.log"
    $err = Join-Path $RuntimeRoot "logs\$($service.Segment).stderr.log"
    Write-SupervisorLog "启动 $($service.Name) :$($service.Port) ..."
    $proc = Start-Process -FilePath $python `
        -ArgumentList @('-m','uvicorn',$service.App,'--host','127.0.0.1','--port',[string]$service.Port) `
        -WorkingDirectory $ProjectRoot -WindowStyle Hidden `
        -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
    Register-DeploymentService $state $service $proc
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        if (Test-ServiceHealth $service) { Write-SupervisorLog "$($service.Name) 已就绪。"; return $true }
        if ($proc.HasExited) { break }
    }
    throw "$($service.Name) 启动后 30 秒仍未就绪，请查看 $err"
}

function Ensure-Gateway {
    $listener = Get-NetTCPConnection -State Listen -LocalPort 80 -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $listener) {
        $args = '-p "{0}" -c conf/nginx.conf' -f (Get-NginxPrefix)
        Start-Process -FilePath $nginx -ArgumentList $args -WorkingDirectory $RuntimeRoot -WindowStyle Hidden | Out-Null
        Start-Sleep -Seconds 2
        Write-SupervisorLog 'Nginx 网关已启动。'
        return $true
    }
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
    $prefix = (Get-NginxPrefix).TrimEnd('/')
    if (-not $owner -or $owner.Name -ne 'nginx.exe' -or $owner.CommandLine -notlike "*$prefix*") {
        throw '80 端口被非本部署 Nginx 占用，拒绝覆盖。'
    }
    return $false
}

function Test-WorkerPresent([string]$Module) {
    if (@(Get-RunningWorker $Module).Count) { return $true }
    # knowledge_worker 的职责在 worker 模式下由 assistant_worker 承担。
    $prefix = 'services.agent_service.app.services.'
    if ($Module -eq ($prefix + 'knowledge_worker') -and @(Get-RunningWorker ($prefix + 'assistant_worker')).Count) {
        return $true
    }
    return $false
}

# 反复崩溃的 Worker 不能无限重启：10 分钟内超过 5 次就暂停自动拉起并告警。
$script:workerRestarts = @{}
function Repair-Workers {
    if (-not $workerModules.Count) { return $false }
    $missing = @($workerModules | Where-Object { -not (Test-WorkerPresent $_) })
    if (-not $missing.Count) { return $false }
    $now = Get-Date
    $retry = @()
    foreach ($module in $missing) {
        # 管道里的 $null 会被当作一个元素，直接做时间减法会抛类型错误。
        $recent = @($script:workerRestarts[$module] | Where-Object { $_ -is [datetime] -and ($now - $_).TotalMinutes -lt 10 })
        $script:workerRestarts[$module] = $recent
        if ($recent.Count -ge 5) {
            Write-SupervisorLog "$module 10 分钟内已拉起 $($recent.Count) 次仍不在运行，暂停自动重启，请人工排查日志。"
            continue
        }
        $retry += $module
    }
    if (-not $retry.Count) { return $false }
    $labels = ($retry | ForEach-Object { $_.Substring($_.LastIndexOf('.') + 1) }) -join ', '
    Write-SupervisorLog "Worker 未运行：$labels，执行拉起。"
    try {
        Start-DeploymentWorkers $python (Get-ManagedState)
    } catch {
        Write-SupervisorLog "Worker 拉起失败：$($_.Exception.Message)"
        return $false
    }
    $ok = $false
    foreach ($module in $retry) {
        $script:workerRestarts[$module] = @($script:workerRestarts[$module] | Where-Object { $_ -is [datetime] }) + @($now)
        if (Test-WorkerPresent $module) {
            $ok = $true
            Write-SupervisorLog "$module 已恢复运行。"
        } else {
            Write-SupervisorLog "$module 拉起后仍未检测到进程，请查看对应 stderr 日志。"
        }
    }
    return $ok
}

function Repair-Once {
    $changed = $false
    foreach ($service in $Services) {
        if (Restart-Service-IfDown $service) { $changed = $true }
    }
    # 关键：必须等全部后端健康后才允许网关转发，避免 auth_request 502。
    $allHealthy = $true
    foreach ($service in $Services) {
        if (-not (Test-ServiceHealth $service)) { $allHealthy = $false; Write-SupervisorLog "$($service.Name) 仍不健康" }
    }
    if (-not $allHealthy) { throw '并非所有后端服务都健康，跳过网关重载以避免 502。' }
    $gatewayStarted = Ensure-Gateway
    # 只在真的有变化时 reload，避免 Watch 模式每轮重写 Nginx 配置/打断长连接。
    if ($changed -or $gatewayStarted) {
        & $nginx -s reload -p (Get-NginxPrefix) -c 'conf/nginx.conf'
        if ($LASTEXITCODE -ne 0) { throw 'Nginx reload 失败。' }
        Write-SupervisorLog 'Nginx 已重载（后端拓扑变更）。'
    }
    # Worker 不参与网关转发，掉线不影响接口健康检查，必须单独巡检。
    if (Repair-Workers) { $changed = $true }
    return $changed
}

Write-SupervisorLog 'supervise.ps1 启动，执行首轮修复。'
$null = Repair-Once
& (Join-Path $PSScriptRoot 'health-check.ps1')
if ($LASTEXITCODE -ne 0) {
    Write-SupervisorLog '统一入口健康检查未通过。'
    throw '统一入口健康检查未通过。'
}
Write-SupervisorLog '首轮修复完成，全部服务健康。'

if ($Watch) {
    Write-SupervisorLog "进入守护模式，每 $IntervalSeconds 秒巡检一次。"
    while ($true) {
        Start-Sleep -Seconds $IntervalSeconds
        try {
            $null = Repair-Once
        } catch {
            Write-SupervisorLog "本轮自愈失败：$($_.Exception.Message)"
        }
    }
}
