@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%backend\.venv\Scripts\python.exe"
set "AGENT_DIR=%ROOT%backend\agent"
set "BACKEND_DIR=%ROOT%backend"

if not exist "%PYTHON%" (
  echo Python virtualenv not found: backend\.venv\Scripts\python.exe
  exit /b 1
)

echo Starting Ollama...
pushd "%AGENT_DIR%"
if errorlevel 1 (
  echo Could not open backend\agent.
  exit /b 1
)
docker compose up -d
if errorlevel 1 (
  popd
  echo Could not start Ollama.
  exit /b 1
)
popd

echo Waiting for Ollama at http://127.0.0.1:11434 ...
set /a TRIES=0
:wait_ollama
curl -sf http://127.0.0.1:11434/ >nul 2>&1
if not errorlevel 1 goto ollama_ready
set /a TRIES+=1
if %TRIES% GEQ 60 (
  echo Ollama did not answer at http://127.0.0.1:11434
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto wait_ollama

:ollama_ready
call :ensure_model bge-m3
if errorlevel 1 exit /b 1
call :ensure_model qwen2.5:7b
if errorlevel 1 exit /b 1

echo Starting agent worker...
cd /d "%BACKEND_DIR%"
"%PYTHON%" agent\worker.py
exit /b %ERRORLEVEL%

:ensure_model
docker exec volunteer-connect-ollama ollama list | findstr /I /C:"%~1" >nul
if not errorlevel 1 (
  echo Model %~1 is already present.
  exit /b 0
)
echo Pulling model %~1...
docker exec volunteer-connect-ollama ollama pull %~1
if errorlevel 1 (
  echo Could not pull model %~1.
  exit /b 1
)
exit /b 0
