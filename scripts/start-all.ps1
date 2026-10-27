param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot

function Test-ServiceReady([string]$Name, [string]$Url) {
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        if ($Name -eq 'Backend') {
            return (($response.Content | ConvertFrom-Json).status -eq 'healthy')
        }
        return ($response.StatusCode -eq 200 -and $response.Content -match '/@vite/client')
    } catch {
        return $false
    }
}

try {
    $projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $projectPython)) {
        throw 'Project Python is missing. Rebuild .venv; see docs/local-startup.md.'
    }
    & $projectPython -c "import uvicorn; from backend.core.config import settings; assert settings.app_port == 8000, 'Frontend proxy requires backend APP_PORT=8000'"
    if ($LASTEXITCODE -ne 0) {
        throw 'Python environment or configuration check failed. See the error above.'
    }
    $null = Get-Command node.exe, npm.cmd -ErrorAction Stop
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'))) {
        throw 'Frontend dependencies are missing. Run npm.cmd ci in the frontend folder.'
    }

    $services = @(
        @{ Name = 'Backend'; Port = 8000; Url = 'http://127.0.0.1:8000/health'; Script = 'start-backend.ps1' },
        @{ Name = 'Frontend'; Port = 5173; Url = 'http://127.0.0.1:5173/'; Script = 'start-frontend.ps1' }
    )
    # Check both ports before opening either service window.
    foreach ($service in $services) {
        $service.Ready = Test-ServiceReady $service.Name $service.Url
        if (-not $service.Ready) {
            $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop |
                Where-Object LocalPort -eq $service.Port)
            if ($listeners.Count -gt 0) {
                throw "$($service.Name) port $($service.Port) is occupied but its readiness check failed. Check the existing process before retrying."
            }
        }
        Write-Host "$($service.Name): environment OK; already running = $($service.Ready)"
    }
    if ($CheckOnly) { exit 0 }

    foreach ($service in $services) {
        if (-not $service.Ready) {
            $scriptPath = Join-Path $PSScriptRoot $service.Script
            Start-Process -FilePath 'powershell.exe' -WorkingDirectory $projectRoot -ArgumentList @(
                '-NoProfile', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$scriptPath`""
            ) | Out-Null
        }
    }
    $deadline = (Get-Date).AddSeconds(45)
    do {
        $allReady = $true
        foreach ($service in $services) {
            if (-not (Test-ServiceReady $service.Name $service.Url)) { $allReady = $false }
        }
        if ($allReady) { break }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    if (-not $allReady) {
        throw 'Startup timed out. Check the frontend/backend windows for errors, including MySQL connectivity.'
    }
    Write-Host 'Ready: http://127.0.0.1:5173/' -ForegroundColor Green
    Write-Host 'Keep service windows open. Press Ctrl+C in each service window to stop it.'
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
