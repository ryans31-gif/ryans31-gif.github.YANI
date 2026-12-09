[CmdletBinding()]
param(
    [switch]$Json,
    [int]$MinimumFreeGB = 20
)

$ErrorActionPreference = "Stop"

function Add-Check {
    param(
        [string]$Name,
        [ValidateSet("pass", "warn", "fail")][string]$Status,
        [string]$Observed,
        [string]$Action
    )
    $script:Checks += [pscustomobject]@{
        name = $Name
        status = $Status
        observed = $Observed
        action = $Action
    }
}

function Get-CommandVersion {
    param([string]$Name, [string[]]$Arguments = @("--version"))
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $command) { return $null }
    try {
        $output = & $command.Source @Arguments 2>&1 | Select-Object -First 1
        return [string]$output
    }
    catch { return "installed (version unavailable)" }
}

$script:Checks = @()
$os = Get-CimInstance Win32_OperatingSystem
$computer = Get-CimInstance Win32_ComputerSystem
$arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
Add-Check "Operating system" "pass" "$($os.Caption) $($os.Version)" "Use a supported Windows 10/11 x64 host."
Add-Check "Architecture" ($(if ($arch -eq "X64") { "pass" } else { "fail" })) $arch "Use an x64 host for the Local Edition images."
Add-Check "Physical memory" ($(if ($computer.TotalPhysicalMemory -ge 8GB) { "pass" } elseif ($computer.TotalPhysicalMemory -ge 4GB) { "warn" } else { "fail" })) "$([math]::Round($computer.TotalPhysicalMemory / 1GB, 1)) GB" "Use at least 8 GB RAM (16 GB recommended for Ollama)."

$systemDrive = Get-Volume -DriveLetter ($env:SystemDrive.TrimEnd(':')) -ErrorAction SilentlyContinue
$freeGB = if ($systemDrive) { [math]::Round($systemDrive.SizeRemaining / 1GB, 1) } else { 0 }
Add-Check "Free disk space" ($(if ($freeGB -ge $MinimumFreeGB) { "pass" } elseif ($freeGB -ge 10) { "warn" } else { "fail" })) "$freeGB GB on $($env:SystemDrive)" "Free at least $MinimumFreeGB GB before pulling images or models."

foreach ($tool in @("git", "node", "npm", "python", "code")) {
    $version = Get-CommandVersion $tool
    Add-Check "Tool: $tool" ($(if ($version) { "pass" } else { "warn" })) ($(if ($version) { $version } else { "not found" })) "Install $tool when using the corresponding development or extension workflow."
}

$dockerVersion = Get-CommandVersion "docker" @("--version")
if (-not $dockerVersion) {
    Add-Check "Docker CLI" "fail" "not found" "Install Docker Desktop and enable the WSL2 engine."
}
else {
    Add-Check "Docker CLI" "pass" $dockerVersion "Keep Docker Desktop on a supported stable release."
    try {
        $info = docker info --format '{{.ServerVersion}}' 2>&1
        if ($LASTEXITCODE -eq 0) {
            Add-Check "Docker daemon" "pass" "server $info" "None."
        }
        else {
            Add-Check "Docker daemon" "fail" (($info | Select-Object -First 1).ToString()) "Start or repair Docker Desktop; no application files are changed by this check."
        }
    }
    catch {
        Add-Check "Docker daemon" "fail" $_.Exception.Message "Start or repair Docker Desktop; no application files are changed by this check."
    }
    try {
        $compose = docker compose version 2>&1
        Add-Check "Docker Compose" ($(if ($LASTEXITCODE -eq 0) { "pass" } else { "fail" })) (($compose | Select-Object -First 1).ToString()) "Install the Compose v2 plugin."
    }
    catch {
        Add-Check "Docker Compose" "fail" $_.Exception.Message "Install the Compose v2 plugin."
    }
}

foreach ($port in @(80, 443, 3000, 8000, 5432, 6379, 5678, 11434)) {
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    Add-Check "Port $port" ($(if ($listener) { "warn" } else { "pass" })) ($(if ($listener) { "in use" } else { "available" })) "Stop the conflicting service or configure a documented alternate port."
}

$result = [pscustomobject]@{
    checked_at = (Get-Date).ToUniversalTime().ToString("o")
    product = "Yani AI Local Edition"
    version = "1.0.0"
    checks = $Checks
    summary = [pscustomobject]@{
        pass = @($Checks | Where-Object status -eq "pass").Count
        warn = @($Checks | Where-Object status -eq "warn").Count
        fail = @($Checks | Where-Object status -eq "fail").Count
    }
}
if ($Json) { $result | ConvertTo-Json -Depth 6 } else {
    $result.checks | Format-Table -AutoSize
    "Summary: pass=$($result.summary.pass) warn=$($result.summary.warn) fail=$($result.summary.fail)"
}
if ($result.summary.fail -gt 0) { exit 2 }
