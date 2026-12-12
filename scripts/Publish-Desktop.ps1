# Windows x64, .NET 8 SDK + Desktop and ASP.NET build workloads.
# Does not start the service or send vehicle commands.
[CmdletBinding()]
param(
    [string]$OutputDirectory,
    [string]$CurlRoot
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'publish-desktop\win-x64' }
$out = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $out) { throw "Output already exists: $out. Choose a new folder; existing files will not be overwritten." }
if ($CurlRoot) {
    $CurlRoot = (Resolve-Path -LiteralPath $CurlRoot).Path
    if (-not (Test-Path -LiteralPath (Join-Path $CurlRoot 'bin\curl.exe'))) { throw 'CurlRoot must contain bin\curl.exe.' }
} else {
    foreach ($candidate in @((Join-Path $root 'AudiConnect.Web\tools\curl'), (Join-Path $root 'tools\curl'), 'C:\tools\curl')) {
        if (Test-Path -LiteralPath (Join-Path $candidate 'bin\curl.exe')) { $CurlRoot = $candidate; break }
    }
}
if ($CurlRoot) {
    $curlVersion = & (Join-Path $CurlRoot 'bin\curl.exe') -q --version
    if ($LASTEXITCODE -ne 0 -or ($curlVersion | Select-Object -First 1) -notmatch '(OpenSSL/|LibreSSL/)' -or ($curlVersion | Select-Object -First 1) -match 'Schannel') { throw 'Portable curl must use OpenSSL or LibreSSL, not Schannel.' }
} else { Write-Warning 'Portable curl not found. Windows 10 Live mode requires a compatible curl; Windows 11 Auto uses native HttpClient.' }
$web = Join-Path $out 'Web'
Push-Location $root
try {
    dotnet publish AudiConnect.Web/AudiConnect.Web.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=false -p:PublishTrimmed=false -o $web
    if ($LASTEXITCODE -ne 0) { throw 'Web publish failed.' }
    dotnet publish AudiConnect.Launcher/AudiConnect.Launcher.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=false -p:PublishTrimmed=false -o $out
    if ($LASTEXITCODE -ne 0) { throw 'Launcher publish failed.' }
    if ($CurlRoot) {
        $dest = Join-Path $web 'tools\curl'
        New-Item -ItemType Directory -Path $dest -Force | Out-Null
        # Copy the entire distribution, including dependent DLLs, CA bundle and notices.
        Get-ChildItem -LiteralPath $CurlRoot -Force | Copy-Item -Destination $dest -Recurse -Force
        $configFile = Join-Path $web 'appsettings.json'
        $config = Get-Content -LiteralPath $configFile -Raw | ConvertFrom-Json
        # Preserve intentionally customized paths. Change only the inherited default.
        if (-not $config.Audi.CurlPath -or $config.Audi.CurlPath -eq 'C:\tools\curl\bin\curl.exe') {
            $config.Audi.CurlPath = 'tools/curl/bin/curl.exe'
            $config | ConvertTo-Json -Depth 32 | Set-Content -LiteralPath $configFile -Encoding UTF8
        }
    }
    foreach ($file in @('AudiConnect.exe', 'Web\AudiConnect.Web.exe', 'Web\wwwroot\index.html', 'Web\appsettings.json', 'Web\Services\vehicle-fields.json')) {
        if (-not (Test-Path -LiteralPath (Join-Path $out $file))) { throw "Missing publish output: $file" }
    }
    foreach ($file in @('LICENSE','THIRD_PARTY_NOTICES.md')) { Copy-Item -LiteralPath (Join-Path $root $file) -Destination $out }
    Copy-Item -LiteralPath (Join-Path $root 'LICENSES') -Destination $out -Recurse
    Copy-Item -LiteralPath (Join-Path $root 'docs\Desktop-Launcher.md') -Destination $out
    Write-Host "Published: $out"
    Write-Host 'Distribute the entire folder. Double-click AudiConnect.exe.'
    Write-Host 'For a simulation-only first test: .\AudiConnect.exe --simulation'
} finally { Pop-Location }
