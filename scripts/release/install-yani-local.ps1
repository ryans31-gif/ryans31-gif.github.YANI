[CmdletBinding(SupportsShouldProcess)]
param(
    [ValidateSet("guided", "advanced", "repair", "upgrade", "uninstall")]
    [string]$Mode = "guided",
    [ValidateSet("lightweight", "standard", "advanced")]
    [string]$ResourceProfile = "standard",
    [ValidateSet("app-only", "archive", "full")]
    [string]$UninstallMode = "app-only",
    [string]$InstallDirectory = "$env:LOCALAPPDATA\\YaniAI",
    [switch]$SkipExtension,
    [switch]$AcceptLicense,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$composeFile = Join-Path $root "docker-compose.production.yml"
$envPath = Join-Path $InstallDirectory ".env"

function New-SecureSecret {
    $bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_').TrimEnd('=')
}
function Confirm-Action([string]$Message) {
    if ($Force) { return $true }
    return ((Read-Host "$Message Type CONFIRM to continue") -ceq "CONFIRM")
}
function Invoke-Preflight {
    & (Join-Path $PSScriptRoot "yani-system-check.ps1")
    if ($LASTEXITCODE -ne 0) { throw "Preflight failed. Repair the host and rerun; no partial installation was created." }
}
function Write-LocalConfig {
    New-Item -ItemType Directory -Force $InstallDirectory | Out-Null
    if (Test-Path $envPath) { return }
    $content = @(
        "YANI_APP_ENV=production",
        "POSTGRES_DB=yani",
        "POSTGRES_USER=yani",
        "POSTGRES_PASSWORD=$(New-SecureSecret)",
        "YANI_JWT_SECRET_KEY=$(New-SecureSecret)",
        "PLUGIN_RUNNER_TOKEN=$(New-SecureSecret)",
        "YANI_ALLOW_MOCK_PROVIDER_IN_PRODUCTION=false",
        "AI_PROVIDER=ollama"
    )
    Set-Content -LiteralPath $envPath -Value $content -Encoding UTF8
    Write-Host "Created local configuration at $envPath (secret values are not displayed)."
}

if (-not $AcceptLicense -and $Mode -ne "uninstall") {
    throw "Review LICENSE and release documentation, then rerun with -AcceptLicense."
}
if ($Mode -eq "uninstall") {
    if (-not (Confirm-Action "Uninstall Yani AI in '$UninstallMode' mode?")) { throw "Uninstall cancelled." }
    if ($UninstallMode -eq "archive") {
        $archive = "$InstallDirectory-archive-$(Get-Date -Format yyyyMMddHHmmss)"
        if (Test-Path $InstallDirectory) { Move-Item -LiteralPath $InstallDirectory -Destination $archive }
    }
    elseif ($UninstallMode -eq "full" -and (Test-Path $InstallDirectory)) {
        Remove-Item -LiteralPath $InstallDirectory -Recurse -Force
    }
    Write-Host "Application files removed or archived. Docker volumes are never deleted automatically."
    exit 0
}

Invoke-Preflight
if ($Mode -eq "guided") { Write-Host "Yani AI Local Edition 1.0.0 guided installation ($ResourceProfile profile)." }
Write-LocalConfig
if (-not (Test-Path $composeFile)) { throw "Missing canonical Compose file: $composeFile" }
docker compose -f $composeFile --env-file $envPath config --quiet
if ($LASTEXITCODE -ne 0) { throw "Compose validation failed; no services were started." }
if ($Mode -in @("guided", "advanced", "repair", "upgrade")) {
    if ($PSCmdlet.ShouldProcess("Yani AI Local Edition", "start the canonical production Compose stack")) {
        docker compose -f $composeFile --env-file $envPath up -d
        if ($LASTEXITCODE -ne 0) { throw "Compose startup failed. Inspect logs; no success is reported." }
    }
}
Write-Host "Installation workflow completed. Run scripts/release/yani-health.ps1 before using the application."
