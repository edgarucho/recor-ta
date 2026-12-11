# Instalador de RECOR-TA para Windows (EDGAR-PC)
# Uso:  powershell -ExecutionPolicy Bypass -File instalar.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Tiene($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function RecargarPath { $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User") }

if (-not (Tiene "py") -and -not (Tiene "python")) {
    Write-Host "Instalando Python 3.12..."
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    RecargarPath
}
if (-not (Tiene "ffmpeg")) {
    Write-Host "Instalando FFmpeg (con NVENC)..."
    winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
    RecargarPath
}

if (-not (Test-Path ".venv")) {
    Write-Host "Creando entorno .venv..."
    if (Tiene "py") { py -3 -m venv .venv } else { python -m venv .venv }
}
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Write-Host "Descargando el modelo de Whisper large-v3 (una sola vez)..."
& .\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('large-v3', device='cpu', compute_type='int8')"

Write-Host ""
Write-Host "RECOR-TA instalado. Prueba:  .\recorta.bat panel"
