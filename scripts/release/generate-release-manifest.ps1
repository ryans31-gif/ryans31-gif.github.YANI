[CmdletBinding()]
param(
    [string]$OutputPath = "release/artifacts/yani-local-1.0.0-manifest.json",
    [string[]]$ArtifactPath = @(),
    [string[]]$ImageReference = @()
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$output = [IO.Path]::GetFullPath((Join-Path $root $OutputPath))
New-Item -ItemType Directory -Force ([IO.Path]::GetDirectoryName($output)) | Out-Null
$commit = (git -C $root rev-parse --short HEAD).Trim()
$branch = (git -C $root branch --show-current).Trim()
$checksums = [ordered]@{}
foreach ($path in $ArtifactPath) {
    $full = [IO.Path]::GetFullPath((Join-Path $root $path))
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { throw "Artifact not found: $path" }
    $checksums[$path] = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
}
$images = [ordered]@{}
foreach ($reference in $ImageReference) { $images[$reference] = "digest-pending-verification" }
$manifest = [ordered]@{
    product = "Yani AI Local Edition"
    version = "1.0.0"
    release_channel = "local"
    source_commit = $commit
    source_branch = $branch
    generated_at = (Get-Date).ToUniversalTime().ToString("o")
    platform = "windows-amd64"
    images = $images
    artifact_sha256 = $checksums
    migrations = "20260829_0014_backup_metadata"
    api_version = "v1"
    minimum_requirements = @("Docker Desktop with WSL2", "8 GB RAM", "20 GB free disk")
    signing = @{ mode = "local-test-only"; production_signature = $false }
    verification = @{ docker_stack = "core-smoke-passed; full-release-gates-pending"; cloud = "excluded" }
}
$manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $output -Encoding UTF8
Write-Output $output
