# Install Kivora from a local checkout and expose the `kivora` command.
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "uv is required: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
}

if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
    Write-Error "pnpm is required: https://pnpm.io/installation"
    exit 1
}

Write-Host "Building the Kivora web UI..."
pnpm install --dir web
pnpm --dir web build

Write-Host "Installing the kivora command..."
uv tool install . --force

Write-Host ""
Write-Host "Kivora is installed."
Write-Host "Run: kivora"
Write-Host "It will ask whether to open the desktop window or your browser."
Write-Host ""
Write-Host "If 'kivora' is not on your PATH, run: uv tool update-shell"
