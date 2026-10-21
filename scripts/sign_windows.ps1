# Sign one Windows file when a certificate is configured.
# Set WINDOWS_SIGNING_PFX to a base64-encoded .pfx and
# WINDOWS_SIGNING_PASSWORD to its password. Without them, the script skips.
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$ErrorActionPreference = "Stop"

if (-not $env:WINDOWS_SIGNING_PFX) {
    Write-Host "Windows signing skipped: WINDOWS_SIGNING_PFX is not configured."
    exit 0
}

if (-not (Test-Path $Path)) {
    throw "Cannot sign missing file: $Path"
}

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" `
    -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1

if (-not $signtool) {
    throw "signtool.exe was not found. Install the Windows SDK."
}

$pfxPath = Join-Path $env:RUNNER_TEMP "kivora-signing.pfx"
try {
    [IO.File]::WriteAllBytes(
        $pfxPath,
        [Convert]::FromBase64String($env:WINDOWS_SIGNING_PFX)
    )
    & $signtool.FullName sign `
        /f $pfxPath `
        /p $env:WINDOWS_SIGNING_PASSWORD `
        /fd SHA256 `
        /tr "http://timestamp.digicert.com" `
        /td SHA256 `
        $Path
    if ($LASTEXITCODE -ne 0) {
        throw "signtool failed with exit code $LASTEXITCODE"
    }
    Write-Host "Signed: $Path"
}
finally {
    if (Test-Path $pfxPath) {
        Remove-Item $pfxPath -Force
    }
}
