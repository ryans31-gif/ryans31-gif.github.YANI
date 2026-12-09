[CmdletBinding()]
param(
    [string]$OutputPath = "",
    [string]$ComposeFile = "docker-compose.production.yml"
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
if (-not $OutputPath) { $OutputPath = Join-Path $env:TEMP "yani-support-$stamp" }
$dir = [IO.Path]::GetFullPath($OutputPath)
New-Item -ItemType Directory -Force $dir | Out-Null

& (Join-Path $PSScriptRoot "yani-system-check.ps1") -Json | Set-Content (Join-Path $dir "system-check.json") -Encoding UTF8
& (Join-Path $PSScriptRoot "yani-health.ps1") -ComposeFile $ComposeFile -Json | Set-Content (Join-Path $dir "health.json") -Encoding UTF8
git -C $root status --short --branch | Set-Content (Join-Path $dir "git-status.txt") -Encoding UTF8
git -C $root diff --check 2>&1 | Set-Content (Join-Path $dir "git-diff-check.txt") -Encoding UTF8

@{
    generated_at = $stamp
    product = "Yani AI Local Edition"
    version = "1.0.0"
    note = "This bundle contains diagnostics only. It intentionally excludes environment files, tokens, request bodies, prompts, database dumps, and private keys."
} | ConvertTo-Json | Set-Content (Join-Path $dir "bundle-metadata.json") -Encoding UTF8

$archive = "$dir.zip"
if (Test-Path $archive) { Remove-Item -LiteralPath $archive -Force }
Compress-Archive -Path (Join-Path $dir "*") -DestinationPath $archive -CompressionLevel Optimal
Write-Output $archive
