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
if (-not (Tiene "ffmpeg") -and -not (Test-Path ".\ffmpeg\bin\ffmpeg.exe")) {
    # copia portátil dentro de la carpeta (no depende de winget ni de permisos de administrador)
    Write-Host "Descargando FFmpeg portátil (con NVENC)..."
    $zip = Join-Path $env:TEMP "ffmpeg-recorta.zip"
    Invoke-WebRequest "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile $zip
    $tmp = Join-Path $env:TEMP "ffmpeg-recorta"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip -DestinationPath $tmp
    $dir = Get-ChildItem $tmp -Directory | Select-Object -First 1
    if (Test-Path ".\ffmpeg") { Remove-Item ".\ffmpeg" -Recurse -Force }
    Move-Item $dir.FullName ".\ffmpeg"
    Remove-Item $zip, $tmp -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "FFmpeg listo en .\ffmpeg\bin"
}

if (-not (Test-Path ".venv")) {
    Write-Host "Creando entorno .venv..."
    if (Tiene "py") { py -3 -m venv .venv } else { python -m venv .venv }
}
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Write-Host "Descargando el modelo de Whisper large-v3 (~3 GB, una sola vez)..."
$env:HF_HUB_DISABLE_XET = "1"   # el descargador xet se cuelga en algunos Windows
$env:HF_HUB_ENABLE_HF_TRANSFER = "0"
& .\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; p=snapshot_download('Systran/faster-whisper-large-v3'); print('Modelo listo en', p)"

Write-Host "Configurando el panel para que arranque con Windows..."
$startup = [Environment]::GetFolderPath("Startup")
$bat = Join-Path $PSScriptRoot "iniciar-panel.bat"
$vbs = "CreateObject(""WScript.Shell"").Run """"""$bat"""""", 0, False"
Set-Content -Path (Join-Path $startup "RECOR-TA panel.vbs") -Value $vbs -Encoding ASCII
Start-Process wscript.exe -ArgumentList "`"$(Join-Path $startup 'RECOR-TA panel.vbs')`""

Write-Host ""
Write-Host "RECOR-TA instalado. Panel: http://127.0.0.1:8765"
