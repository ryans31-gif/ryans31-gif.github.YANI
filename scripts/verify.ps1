$ErrorActionPreference = "Stop"

$WindowsVenvPython = Join-Path $PSScriptRoot "../backend/.venv/Scripts/python.exe"
$UnixVenvPython = Join-Path $PSScriptRoot "../backend/.venv/bin/python"
if (Test-Path $WindowsVenvPython) {
    $BackendPython = $WindowsVenvPython
}
elseif (Test-Path $UnixVenvPython) {
    $BackendPython = $UnixVenvPython
}
else {
    $BackendPython = "python"
}

Write-Host "Checking backend..."
Push-Location "$PSScriptRoot/../backend"
try {
    & $BackendPython -m ruff check .
    & $BackendPython -m ruff format --check .
    & $BackendPython -m mypy
    & $BackendPython -m pytest
}
finally {
    Pop-Location
}

Write-Host "Checking frontend..."
Push-Location "$PSScriptRoot/../frontend"
try {
    npm run check
}
finally {
    Pop-Location
}

Write-Host "Checking VS Code extension..."
Push-Location "$PSScriptRoot/../extension"
try {
    npm run build
}
finally {
    Pop-Location
}

Write-Host "All checks passed."
