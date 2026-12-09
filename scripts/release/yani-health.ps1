[CmdletBinding()]
param(
    [string]$ComposeFile = "docker-compose.yml",
    [string]$ApiUrl = "http://127.0.0.1:8000/api/v1/health",
    [string]$FrontendUrl = "http://127.0.0.1:3000/healthz",
    [switch]$Json
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$checks = @()

function Add-HealthCheck { param([string]$Name, [string]$Status, [string]$Details)
    $script:checks += [pscustomobject]@{ name = $Name; status = $Status; details = $Details }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Add-HealthCheck "docker" "blocked" "Docker CLI is not installed."
}
else {
    try {
        $compose = docker compose -f (Join-Path $root $ComposeFile) ps --format json 2>&1
        if ($LASTEXITCODE -eq 0) { Add-HealthCheck "compose" "pass" "Compose status queried." }
        else { Add-HealthCheck "compose" "blocked" (($compose | Select-Object -First 1).ToString()) }
    }
    catch { Add-HealthCheck "compose" "blocked" $_.Exception.Message }
}

foreach ($endpoint in @(@{ name = "backend"; url = $ApiUrl }, @{ name = "frontend"; url = $FrontendUrl })) {
    try {
        $response = Invoke-WebRequest -Uri $endpoint.url -Method Get -TimeoutSec 5 -UseBasicParsing
        Add-HealthCheck $endpoint.name ($(if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) { "pass" } else { "fail" })) "HTTP $($response.StatusCode)"
    }
    catch { Add-HealthCheck $endpoint.name "blocked" "Endpoint unavailable; no response body recorded." }
}

$result = [pscustomobject]@{ checked_at = (Get-Date).ToUniversalTime().ToString("o"); checks = $checks }
if ($Json) { $result | ConvertTo-Json -Depth 5 } else { $checks | Format-Table -AutoSize }
