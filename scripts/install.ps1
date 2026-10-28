# Kivora Official CLI Installer for Windows
# Usage in Command Prompt or PowerShell:
#   powershell -c "irm https://kivora.ubaidullahsaeed.me/install.ps1 | iex"

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "   _  ___                     " -ForegroundColor Magenta
Write-Host "  | |/ (_)_ _____  _______ _  " -ForegroundColor Magenta
Write-Host "  | ' <| \ V / _ \/ __/ _ \`/  " -ForegroundColor Magenta
Write-Host "  |_|\_\_|\_/\___/_/  \_,_/   " -ForegroundColor Magenta
Write-Host ""
Write-Host "Kivora - The Local-First AI Study Copilot" -ForegroundColor White
Write-Host "Installing Kivora onto your machine..."
Write-Host ""

# 1. Add common user bin folders to PATH for this session
$localBin = "$env:USERPROFILE\.local\bin"
$cargoBin = "$env:USERPROFILE\.cargo\bin"
if ($env:Path -notlike "*$localBin*") { $env:Path = "$localBin;$env:Path" }
if ($env:Path -notlike "*$cargoBin*") { $env:Path = "$cargoBin;$env:Path" }

# 2. Check for uv package manager, install if missing
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Setting up isolated runtime manager (uv)..." -ForegroundColor Cyan
    try {
        & powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    } catch {
        Write-Error "Failed to install uv automatically. Please install uv manually: https://docs.astral.sh/uv/"
        exit 1
    }
    if ($env:Path -notlike "*$localBin*") { $env:Path = "$localBin;$env:Path" }
    if ($env:Path -notlike "*$cargoBin*") { $env:Path = "$cargoBin;$env:Path" }
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Could not locate 'uv'. Please restart your terminal or install uv from https://docs.astral.sh/uv/"
    exit 1
}

$uvVer = & uv --version
Write-Host "Found uv: $uvVer" -ForegroundColor Green

# 3. Download and install Kivora CLI tool
$wheelUrl = if ($env:KIVORA_WHEEL_URL) {
    $env:KIVORA_WHEEL_URL
} else {
    "https://kivora.ubaidullahsaeed.me/api/download?os=cli"
}

Write-Host "Downloading and installing Kivora..." -ForegroundColor Cyan
& uv tool install --force --reinstall --no-cache --python 3.12 "$wheelUrl"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install Kivora tool."
    exit $LASTEXITCODE
}

# 4. Resolve the installed kivora.exe path
$kivoraCmd = Get-Command kivora -ErrorAction SilentlyContinue
$kivoraExe = if ($kivoraCmd) { $kivoraCmd.Source } else { Join-Path $localBin "kivora.exe" }

# 5. Create Desktop and Start Menu Shortcuts so the user never needs the terminal again
try {
    $wsh = New-Object -ComObject WScript.Shell

    # Desktop shortcut
    $desktopDir = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Desktop)
    if ($desktopDir -and (Test-Path $desktopDir)) {
        $desktopLnk = Join-Path $desktopDir "Kivora.lnk"
        $shortcut = $wsh.CreateShortcut($desktopLnk)
        $shortcut.TargetPath = $kivoraExe
        $shortcut.WorkingDirectory = $env:USERPROFILE
        $shortcut.Description = "Kivora - Local-First AI Study Copilot"
        $shortcut.Save()
        Write-Host "Created Desktop shortcut: Kivora" -ForegroundColor Green
    }

    # Start Menu shortcut
    $programsDir = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Programs)
    if ($programsDir -and (Test-Path $programsDir)) {
        $startLnk = Join-Path $programsDir "Kivora.lnk"
        $startShortcut = $wsh.CreateShortcut($startLnk)
        $startShortcut.TargetPath = $kivoraExe
        $startShortcut.WorkingDirectory = $env:USERPROFILE
        $startShortcut.Description = "Kivora - Local-First AI Study Copilot"
        $startShortcut.Save()
        Write-Host "Created Start Menu shortcut: Kivora" -ForegroundColor Green
    }
} catch {
    Write-Warning "Could not create desktop shortcut automatically. You can launch Kivora anytime by typing 'kivora'."
}

# 6. Update user's permanent environment PATH
try {
    & uv tool update-shell
} catch {}

Write-Host ""
Write-Host "Kivora is ready!" -ForegroundColor Green
Write-Host "Launching Kivora now..." -ForegroundColor Cyan
Write-Host ""
Write-Host "Next time, simply double-click the Kivora icon on your Desktop or Start Menu!" -ForegroundColor Yellow
Write-Host ""

# 7. Launch Kivora immediately
if (Test-Path $kivoraExe) {
    Start-Process -FilePath $kivoraExe
}
