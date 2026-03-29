# Installs packages from requirements.txt. Run from this folder:
#   Right-click -> Run with PowerShell
#   or:  powershell -ExecutionPolicy Bypass -File .\install_dependencies.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Project folder: $PSScriptRoot" -ForegroundColor Cyan

if (Get-Command py -ErrorAction SilentlyContinue) {
    py -3 -m pip install --upgrade pip
    py -3 -m pip install -r "$PSScriptRoot\requirements.txt"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    python -m pip install --upgrade pip
    python -m pip install -r "$PSScriptRoot\requirements.txt"
} else {
    Write-Host "Python not found. Install Python 3.10+ from https://www.python.org/downloads/ (enable Add to PATH)." -ForegroundColor Red
    exit 1
}

Write-Host "`nStart the app:" -ForegroundColor Green
if (Get-Command py -ErrorAction SilentlyContinue) {
    Write-Host "  py -3 -m streamlit run app.py"
} else {
    Write-Host "  python -m streamlit run app.py"
}
