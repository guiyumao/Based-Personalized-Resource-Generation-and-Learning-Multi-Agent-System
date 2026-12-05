$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$docker = (Get-Command docker.exe -ErrorAction Stop).Source

# This deployment uses the Docker Desktop Linux engine and these existing containers.
# Keep the existing data volumes and the containers' configured restart policies.
$containers = @('zhixue-sakurafrp-chroma', 'learning-redis', 'learning-rabbitmq', 'learning-neo4j')
$engine = '\\.\pipe\dockerDesktopLinuxEngine'
if (-not (Test-Path -LiteralPath $engine)) {
    & $docker desktop start --detach --timeout 20
    exit $LASTEXITCODE
}

$failed = $false
foreach ($container in $containers) {
    $state = & $docker --context desktop-linux inspect --type container --format '{{.HostConfig.RestartPolicy.Name}} {{.State.Status}}' $container
    if ($LASTEXITCODE -ne 0) {
        $failed = $true
        continue
    }
    if ($state -in @('unless-stopped exited', 'unless-stopped created')) {
        & $docker --context desktop-linux start $container
        if ($LASTEXITCODE -ne 0) { $failed = $true }
    } elseif ($state -notin @('unless-stopped running', 'unless-stopped restarting')) {
        Write-Warning "$container has unexpected state: $state"
        $failed = $true
    }
}
if ($failed) { exit 1 }
