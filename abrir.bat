@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale em python.org e marque "Add Python to PATH".
  pause
  exit /b 1
)
%PY% -c "import webview" >nul 2>nul
if errorlevel 1 (
  echo Preparando a janela do programa, so na primeira vez...
  %PY% -m pip install -r requirements.txt
)
start "" %PY%w tarefas_rs.py
if errorlevel 1 %PY% tarefas_rs.py
