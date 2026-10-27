param([string]$Origin, [string]$WpsPath)
$ErrorActionPreference = 'Stop'
try {
    if (!$Origin) { $Origin = Read-Host 'Paste the todo website origin (example: https://todo.example.com)' }
    $site = [Uri]$Origin
    if (!$site.IsAbsoluteUri -or $site.Scheme -notin @('http', 'https') -or $site.UserInfo -or $site.Query -or $site.Fragment -or $site.AbsolutePath -ne '/') {
        throw 'Enter only the website origin, including its port if needed, without a page path.'
    }
    if (!$WpsPath) {
        foreach ($key in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths\wps.exe', 'HKLM:\Software\Microsoft\Windows\CurrentVersion\App Paths\wps.exe')) {
            if (Test-Path -LiteralPath $key) {
                $candidate = (Get-Item -LiteralPath $key).GetValue('')
                if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) { $WpsPath = $candidate; break }
            }
        }
    }
    if (!$WpsPath) {
        Add-Type -AssemblyName System.Windows.Forms
        $picker = New-Object System.Windows.Forms.OpenFileDialog
        $picker.Title = 'Select WPS Office wps.exe'
        $picker.Filter = 'WPS Office|wps.exe'
        if ($picker.ShowDialog() -ne 'OK') { throw 'Installation cancelled.' }
        $WpsPath = $picker.FileName
    }
    $WpsPath = (Resolve-Path -LiteralPath $WpsPath).Path
    if ([IO.Path]::GetFileName($WpsPath) -ine 'wps.exe') { throw 'Select the installed wps.exe.' }
    $installDir = Join-Path $env:LOCALAPPDATA 'TodoWps'
    New-Item -ItemType Directory -Path $installDir -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Open-Wps.ps1') -Destination (Join-Path $installDir 'Open-Wps.ps1') -Force
    @{ origin = $site.GetLeftPart([UriPartial]::Authority); wps = $WpsPath } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $installDir 'config.json') -Encoding UTF8
    $protocol = 'HKCU:\Software\Classes\todo-wps'
    New-Item -Path "$protocol\shell\open\command" -Force | Out-Null
    Set-Item -LiteralPath $protocol -Value 'URL:Todo WPS attachment'
    New-ItemProperty -LiteralPath $protocol -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
    $powershell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $handler = Join-Path $installDir 'Open-Wps.ps1'
    Set-Item -LiteralPath "$protocol\shell\open\command" -Value ('"{0}" -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{1}" -LaunchUri "%1"' -f $powershell, $handler)
    Write-Host 'Installed for the current Windows user. Return to the website and click Open with WPS.'
} catch { Write-Error $_ -ErrorAction Continue; exit 1 }
