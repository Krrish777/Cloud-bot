@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "BUNDLED=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

if exist "%BUNDLED%" (
  pushd "%PROJECT_ROOT%"
  "%BUNDLED%" -m unittest discover -s tests
  popd
  goto :eof
)

where py >nul 2>nul
if %errorlevel%==0 (
  pushd "%PROJECT_ROOT%"
  py -3 -m unittest discover -s tests
  popd
  goto :eof
)

where python >nul 2>nul
if %errorlevel%==0 (
  pushd "%PROJECT_ROOT%"
  python -m unittest discover -s tests
  popd
  goto :eof
)

echo Python was not found. Install Python 3.10+.
pause
