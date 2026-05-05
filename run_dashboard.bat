@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "BUNDLED=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

echo Starting Cloud Thrift dashboard...
echo Open http://127.0.0.1:8000

if exist "%BUNDLED%" (
  "%BUNDLED%" "%PROJECT_ROOT%server.py" --host 127.0.0.1 --port 8000
  goto :eof
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%PROJECT_ROOT%server.py" --host 127.0.0.1 --port 8000
  goto :eof
)

where python >nul 2>nul
if %errorlevel%==0 (
  python "%PROJECT_ROOT%server.py" --host 127.0.0.1 --port 8000
  goto :eof
)

echo Python was not found. Install Python 3.10+.
pause
