@echo off
rem Actualiza RECOR-TA y deja el panel corriendo en http://127.0.0.1:8765
cd /d "%~dp0"
git pull -q
"%~dp0.venv\Scripts\python.exe" -m pip install -q -r requirements.txt
"%~dp0.venv\Scripts\python.exe" -m recorta panel --no-abrir
