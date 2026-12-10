param(
    [string]$Pin = "1234",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
    .\.venv\Scripts\pip.exe install -r requirements.txt
}

$env:PC_REMOTE_PIN = $Pin
$env:PC_REMOTE_PORT = "$Port"

Write-Host "Starting PC Remote + Antigravity AI Server on port $Port (PIN: $Pin)..."
.\.venv\Scripts\python.exe server.py
