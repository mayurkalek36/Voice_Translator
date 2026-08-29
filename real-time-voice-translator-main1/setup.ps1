# LinguaSync setup script (Windows PowerShell)
# Usage: .\setup.ps1 [-Offline] [-Web] [-Camera] [-VoiceClone]

param(
    [switch]$Offline,
    [switch]$Web,
    [switch]$Camera,
    [switch]$VoiceClone,
    [switch]$All
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "LinguaSync v3 Setup" -ForegroundColor Cyan

if (-not (Test-Path "env")) {
    Write-Host "Creating virtual environment..."
    python -m venv env
}

Write-Host "Activating virtual environment..."
& ".\env\Scripts\Activate.ps1"

Write-Host "Installing core dependencies..."
pip install --upgrade pip wheel
pip install -r requirements.txt

if ($Offline -or $All) {
    Write-Host "Installing offline AI stack..."
    pip install -r requirements-offline.txt
}

if ($Web -or $All) {
    Write-Host "Installing web server..."
    pip install -r requirements-web.txt
}

if ($Camera -or $All) {
    Write-Host "Installing camera OCR..."
    pip install -r requirements-camera.txt
}

if ($VoiceClone -or $All) {
    Write-Host "Installing voice cloning (XTTS) — this may take a while..."
    pip install -r requirements-voiceclone.txt
}

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "  Desktop app:  python main.py"
Write-Host "  Web server:   python run_server.py"
Write-Host "  Full offline: .\setup.ps1 -Offline"
Write-Host "  Everything:   .\setup.ps1 -All"
