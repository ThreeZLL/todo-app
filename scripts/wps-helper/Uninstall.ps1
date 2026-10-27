$ErrorActionPreference = 'Stop'
$protocol = 'HKCU:\Software\Classes\todo-wps'
if (Test-Path -LiteralPath $protocol) {
    Remove-Item -LiteralPath $protocol -Recurse -Force
}
Write-Host 'Protocol unregistered. Local copies remain in %LOCALAPPDATA%\TodoWps\Files.'
