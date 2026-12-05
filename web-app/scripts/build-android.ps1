param(
    # Build a signed release APK (assembleRelease) instead of the debug one.
    # Requires android/keystore.properties; see web-app/ANDROID.md.
    [switch]$Release
)

$ErrorActionPreference = 'Stop'
$webRoot = Split-Path -Parent $PSScriptRoot
$androidRoot = Join-Path $webRoot 'android'
$androidEnv = Join-Path $webRoot '.env.android'

if (-not (Test-Path -LiteralPath $androidEnv)) {
    throw 'Create web-app/.env.android from .env.android.example and set backend URLs reachable from the target device.'
}

# Gradle download + assemble and the Capacitor asset copy need headroom. A full
# disk produced ENOSPC during copy and a truncated gradle zip that failed to
# unzip, both recoverable only by hand. Fail fast with an actionable message.
# A first build must download+unzip Gradle (~2 GB); incremental builds whose
# distribution is already usable need far less (~800 MB).
# "Gradle is ready" has two independent signals: the wrapper distribution is in
# ~/.gradle/wrapper/dists, OR a daemon for this exact version has run before
# (a daemon cannot start without an unpacked distribution). Relying on dists
# alone is brittle: IDE installs / cleanup can move or remove it while Gradle
# still runs fine, which would wrongly demand 2 GB for every rebuild.
$gradleHome = Join-Path $env:USERPROFILE '.gradle'
$gradleDistDir = Join-Path $gradleHome 'wrapper\dists'
$gradleDaemonDir = Join-Path $gradleHome 'daemon'
$wrapperUrl = Select-String -Path (Join-Path $androidRoot 'gradle\wrapper\gradle-wrapper.properties') -Pattern 'distributionUrl=.*/([^/]+)-bin\.zip' -ErrorAction SilentlyContinue
$gradleVersion = if ($wrapperUrl) { $wrapperUrl.Matches[0].Groups[1].Value } else { '' }
$gradleNumber = $gradleVersion -replace '^gradle-', ''
$distCached = $gradleVersion -and (Get-ChildItem -LiteralPath $gradleDistDir -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "$gradleVersion-*" }).Count -gt 0
$daemonRan = $gradleNumber -and (Test-Path -LiteralPath (Join-Path $gradleDaemonDir $gradleNumber))
$gradleCached = $distCached -or $daemonRan
$minFreeBytes = if ($gradleCached) { 800MB } else { 2GB }
$driveName = (Get-Item -LiteralPath $webRoot).PSDrive.Name
$freeBytes = (Get-PSDrive -Name $driveName -PSProvider FileSystem).Free
if ($freeBytes -lt $minFreeBytes) {
    throw "Drive ${driveName}: has $([math]::Round($freeBytes/1GB,2)) GB free; the Android build needs at least $([math]::Round($minFreeBytes/1GB,2)) GB. Clean temporary files and retry."
}

$envLines = Get-Content -LiteralPath $androidEnv
$usesHttpBackend = $false
$httpHosts = New-Object System.Collections.Generic.List[string]
$requiredKeys = @(
    'VITE_USER_API_BASE_URL',
    'VITE_AGENT_API_BASE_URL',
    'VITE_RESOURCE_API_BASE_URL',
    'VITE_EVALUATION_API_BASE_URL',
    'VITE_TEACHER_API_BASE_URL',
    'VITE_SYSTEM_API_BASE_URL'
)
foreach ($key in $requiredKeys) {
    $entry = $envLines | Where-Object { $_ -match "^\s*$([regex]::Escape($key))=(.+)$" } | Select-Object -First 1
    if (-not $entry) { throw "Missing or empty $key in .env.android" }
    if ($entry -match '=(https?://)?(localhost|127\.0\.0\.1)(:|/|$)') {
        throw "$key points to this device. Use a backend domain, LAN address, or Android emulator host address instead."
    }
    if ($entry -match '=http://([^:/]+)') {
        $usesHttpBackend = $true
        if (-not $httpHosts.Contains($Matches[1])) { $httpHosts.Add($Matches[1]) }
    }
}
$env:CAPACITOR_ANDROID_SCHEME = if ($usesHttpBackend) { 'http' } else { 'https' }

# AGP compiles with "invalid source release: 21" unless the JDK is >= 21, and
# Gradle 8.14.x refuses to run on Java 25 at all ("Unsupported class file major
# version 69"), so the usable window is 21..24. Pick by version, not by path
# order: a global JAVA_HOME usually points at an older JDK for other projects,
# and the Android Studio JBR can be newer than Gradle supports.
$minJdkMajor = 21
$maxJdkMajor = 24

function Get-JavaMajorVersion {
    param([string]$JavaExe)
    # java.exe -version writes to stderr, which under $ErrorActionPreference=Stop
    # raises NativeCommandError. Use a .NET process to capture stderr cleanly.
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $JavaExe
    $psi.Arguments = '-version'
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $null = $proc.Start()
    $line = $proc.StandardError.ReadLine()
    $proc.WaitForExit()
    $proc.Close()
    # openjdk version "25.0.4" ... / java version "1.8.0_..." (legacy 1.x)
    if ("$line" -match '"(\d+)(?:\.(\d+))?') {
        $major = [int]$Matches[1]
        if ($major -eq 1) { return [int]$Matches[2] }
        return $major
    }
    return 0
}

$jdkCandidateRoots = @()
if ($env:ANDROID_STUDIO_JBR) { $jdkCandidateRoots += $env:ANDROID_STUDIO_JBR }
if ($env:JAVA_HOME) { $jdkCandidateRoots += $env:JAVA_HOME }
$jdkCandidateRoots += (Join-Path $env:ProgramFiles 'Android\Android Studio\jbr')
$jdkCandidateRoots += (Join-Path $env:LOCALAPPDATA 'Programs\Android Studio\jbr')
# Installed JDKs (IntelliJ/Android Studio downloads live under ~/.jdks).
foreach ($root in @((Join-Path $env:USERPROFILE '.jdks'), (Join-Path $env:ProgramFiles 'Java'))) {
    if (Test-Path -LiteralPath $root) {
        $jdkCandidateRoots += (Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    }
}

$jdkVersions = @()
foreach ($root in ($jdkCandidateRoots | Where-Object { $_ } | Select-Object -Unique)) {
    $javaExe = Join-Path $root 'bin\java.exe'
    if (Test-Path -LiteralPath $javaExe) {
        $jdkVersions += [pscustomobject]@{ Path = $root; Major = (Get-JavaMajorVersion $javaExe) }
    }
}

$selectedJdk = $jdkVersions |
    Where-Object { $_.Major -ge $minJdkMajor -and $_.Major -le $maxJdkMajor } |
    Sort-Object Major |
    Select-Object -First 1
if (-not $selectedJdk) {
    $found = ($jdkVersions | ForEach-Object { "Java $($_.Major) at $($_.Path)" }) -join ' | '
    throw "No JDK in $minJdkMajor..$maxJdkMajor found; Gradle 8.14.3 rejects Java 25+. Found: $found. Install JDK $minJdkMajor or point ANDROID_STUDIO_JBR at one."
}
$env:JAVA_HOME = $selectedJdk.Path
Write-Host "Using JDK $($selectedJdk.Major): $($selectedJdk.Path)"

if (-not $env:ANDROID_HOME) {
    $defaultSdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
    if (Test-Path -LiteralPath $defaultSdk) { $env:ANDROID_HOME = $defaultSdk }
}
if (-not $env:ANDROID_HOME) { throw 'Set ANDROID_HOME to the Android SDK directory.' }

$buildType = if ($Release) { 'release' } else { 'debug' }
$apkPath = Join-Path $androidRoot "app\build\outputs\apk\$buildType\app-$buildType.apk"

if ($Release) {
    $keystoreProps = Join-Path $androidRoot 'keystore.properties'
    if (-not (Test-Path -LiteralPath $keystoreProps)) {
        throw 'Release build needs android/keystore.properties plus the .jks it points at. See web-app/ANDROID.md (签名 release APK).'
    }

    # Keep the APK's cleartext posture in sync with the URLs baked into it:
    # HTTPS-only backends stay HTTPS-only; LAN HTTP backends get cleartext for
    # those exact hosts and nothing else. Generated per build, never edited by hand.
    $releaseResDir = Join-Path $androidRoot 'app\src\release\res\xml'
    New-Item -ItemType Directory -Path $releaseResDir -Force | Out-Null
    $domainBlock = ''
    if ($httpHosts.Count -gt 0) {
        $domainBlock = "    <domain-config cleartextTrafficPermitted=""true"">`n"
        foreach ($hostName in $httpHosts) {
            $domainBlock += "        <domain includeSubdomains=""false"">$hostName</domain>`n"
        }
        $domainBlock += "    </domain-config>`n"
    }
    $configXml = @"
<?xml version="1.0" encoding="utf-8"?>
<!-- Generated by scripts/build-android.ps1 from .env.android. Do not edit. -->
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
$domainBlock</network-security-config>
"@
    $configPath = Join-Path $releaseResDir 'network_security_config.xml'
    [System.IO.File]::WriteAllText($configPath, $configXml, (New-Object System.Text.UTF8Encoding $false))

    if ($httpHosts.Count -gt 0) {
        Write-Warning "Release APK permits cleartext HTTP only to: $($httpHosts -join ', '). LAN/ad-hoc testing only - use HTTPS domains before distributing."
    }
    else {
        Write-Host 'Release APK is HTTPS-only (no cleartext exceptions).'
    }
}

Push-Location $webRoot
try {
    & npm run android:sync
    if ($LASTEXITCODE -ne 0) { throw 'Capacitor sync failed.' }

    $gradleTask = if ($Release) { 'assembleRelease' } else { 'assembleDebug' }
    Push-Location $androidRoot
    try {
        & .\gradlew.bat $gradleTask
        if ($LASTEXITCODE -ne 0) { throw "Android $buildType APK build failed." }
    }
    finally { Pop-Location }

    Write-Host "APK: $apkPath"
}
finally { Pop-Location }
