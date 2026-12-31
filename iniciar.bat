@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Preparando o projeto pela primeira vez...
  python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
rem Atende os celulares do mesmo Wi-Fi. O Windows pode perguntar: permita so em redes privadas.
set TORRA_REDE=sim
start "" /min cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8030"
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8030
