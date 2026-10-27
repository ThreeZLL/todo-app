$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$projectPython = Join-Path (Get-Location) '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'Project Python is missing. Create .venv and install requirements.txt first; see docs/local-startup.md.'
}
& $projectPython main.py
exit $LASTEXITCODE
