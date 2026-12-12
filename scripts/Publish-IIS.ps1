# Run on the Windows development PC. Does not modify IIS or execute live vehicle commands. V6.3 appsettings defaults to live controls enabled.
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  dotnet restore AudiConnect.sln
  if ($LASTEXITCODE -ne 0) { throw 'Restore failed' }
  dotnet build AudiConnect.sln -c Release --no-restore
  if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
  dotnet run --project AudiConnect.Tests -c Release --no-build
  if ($LASTEXITCODE -ne 0) { throw 'Offline tests failed' }
  $out = Join-Path (Get-Location) 'publish-iis'
  dotnet publish AudiConnect.Web/AudiConnect.Web.csproj -c Release --no-restore -o $out
  if ($LASTEXITCODE -ne 0) { throw 'Publish failed' }
  Write-Host "Published: $out"
  Write-Host 'Follow docs/IIS.md; IIS configuration is not changed by this script.'
} finally { Pop-Location }
