param([Parameter(Mandatory = $true)][string]$LaunchUri)
$ErrorActionPreference = 'Stop'
try {
    # The protocol contains base64url JSON only, never shell commands or local paths.
    if ($args.Count -or $LaunchUri.Length -gt 8192 -or $LaunchUri -cnotmatch '^todo-wps://open/([A-Za-z0-9_-]+)/?$') { throw 'Invalid WPS launch request.' }
    $encoded = $Matches[1].Replace('-', '+').Replace('_', '/')
    $encoded = $encoded.PadRight($encoded.Length + (4 - $encoded.Length % 4) % 4, '=')
    $payload = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded)) | ConvertFrom-Json
    $config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw | ConvertFrom-Json
    $origin = [Uri]$payload.origin
    if (!$origin.IsAbsoluteUri -or $origin.Scheme -notin @('https', 'http') -or $origin.UserInfo -or $origin.Query -or $origin.Fragment -or $origin.AbsolutePath -ne '/' -or $origin.GetLeftPart([UriPartial]::Authority) -cne $config.origin) {
        throw 'This website is not the configured todo website. Reinstall the helper for the correct origin.'
    }
    if ($payload.ticket -cnotmatch '^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$') { throw 'Invalid download ticket.' }
    $extension = [string]$payload.extension
    if ($extension -cnotin @('doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf')) { throw 'Unsupported file type.' }
    $name = [IO.Path]::GetFileName([string]$payload.file_name)
    $name = [regex]::Replace($name, '[<>:"/\\|?*\x00-\x1f]', '_').Trim().TrimEnd('.')
    if (!$name -or $name.Length -gt 140) { $name = 'attachment.' + $extension }
    if ([IO.Path]::GetExtension($name).ToLowerInvariant() -cne ('.' + $extension)) { throw 'File extension mismatch.' }
    if ($name -match '^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\.') { $name = 'file_' + $name }
    $exe = [string]$config.wps
    if ([IO.Path]::GetFileName($exe) -ine 'wps.exe' -or !(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'WPS was moved or removed. Please reinstall the helper.' }
    $officeExe = if ($extension -in @('xls', 'xlsx')) { 'et.exe' } elseif ($extension -in @('ppt', 'pptx')) { 'wpp.exe' } else { 'wps.exe' }
    $candidate = Join-Path ([IO.Path]::GetDirectoryName($exe)) $officeExe
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { $exe = $candidate }
    $folder = Join-Path $env:LOCALAPPDATA ('TodoWps\Files\' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $target = Join-Path $folder $name
    Add-Type -AssemblyName System.Net.Http
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $handler = New-Object Net.Http.HttpClientHandler
    $handler.AllowAutoRedirect = $false
    $client = New-Object Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(120)
    $client.DefaultRequestHeaders.Add('X-Native-Ticket', [string]$payload.ticket)
    $request = New-Object Net.Http.HttpRequestMessage([Net.Http.HttpMethod]::Post, ($config.origin + '/api/v1/native-open/download'))
    try {
        $response = $client.SendAsync($request, [Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
        if (!$response.IsSuccessStatusCode) { throw ('Download failed (' + [int]$response.StatusCode + '). Return to the website and click Open with WPS again.') }
        if ($response.Content.Headers.ContentLength -gt 209715200) { throw 'Attachment exceeds 200 MB.' }
        $stream = $response.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
        $output = [IO.File]::Create($target)
        try {
            $buffer = New-Object byte[] 65536
            $total = 0
            $deadline = [DateTime]::UtcNow.AddMinutes(2)
            while ($true) {
                $read = $stream.ReadAsync($buffer, 0, $buffer.Length)
                if (!$read.Wait(30000)) { throw 'Download timed out.' }
                $count = $read.GetAwaiter().GetResult()
                if ($count -eq 0) { break }
                $total += $count
                if ($total -gt 209715200 -or [DateTime]::UtcNow -gt $deadline) { throw 'Attachment too large or download timed out.' }
                $output.Write($buffer, 0, $count)
            }
        } finally { $output.Dispose(); $stream.Dispose() }
    } finally { if ($response) { $response.Dispose() }; $request.Dispose(); $client.Dispose(); $handler.Dispose() }
    # Preserve the downloaded-file security marker; do not bypass Office protections.
    Set-Content -LiteralPath $target -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ASCII
    $process = New-Object Diagnostics.ProcessStartInfo
    $process.FileName = $exe
    $process.Arguments = '"' + $target + '"'
    $process.UseShellExecute = $false
    [Diagnostics.Process]::Start($process) | Out-Null
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Todo - WPS', 'OK', 'Error') | Out-Null
    exit 1
}
