$ErrorActionPreference = 'Stop'
$dest = Join-Path $PSScriptRoot '../AudiConnect.Web/wwwroot/images'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$urls = @(
    'https://upload.wikimedia.org/wikipedia/commons/f/f7/Audi_Q6_e-tron_DSC_7041.jpg',
    'https://upload.wikimedia.org/wikipedia/commons/5/57/Audi_Q6_e-tron_DSC_7043.jpg',
    'https://upload.wikimedia.org/wikipedia/commons/9/9c/Audi_Q6_e-tron_IMG_0129.jpg'
)
for ($i=0; $i -lt $urls.Count; $i++) {
    $target = Join-Path $dest ('q6-{0:00}.jpg' -f ($i+1))
    if (Test-Path $target) { Write-Host "Exists: $target"; continue }
    $tmp = "$target.download"
    try {
        Invoke-WebRequest -Uri $urls[$i] -UseBasicParsing -UserAgent 'AudiConnect-PersonalGallery/1.0 (local dashboard photo setup)' -OutFile $tmp -TimeoutSec 120
        $bytes = [IO.File]::ReadAllBytes($tmp)
        if ($bytes.Length -lt 4 -or $bytes[0] -ne 255 -or $bytes[1] -ne 216) { throw 'Not a JPEG image' }
        Move-Item -LiteralPath $tmp -Destination $target
        Write-Host "Saved: $target"
    } finally { if (Test-Path $tmp) { Remove-Item -LiteralPath $tmp -Force } }
}
Write-Host 'Photo setup finished. Refresh the dashboard or republish to IIS.'
