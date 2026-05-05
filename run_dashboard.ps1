$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonArgs = @()

if (Test-Path $BundledPython) {
  $Python = $BundledPython
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
  $Python = (Get-Command py).Source
  $PythonArgs = @("-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
  $Python = (Get-Command python).Source
} else {
  throw "Python was not found. Install Python 3.10+ or run inside Codex with the bundled runtime."
}

Write-Host "Starting Cloud Thrift dashboard..."
Write-Host "Open http://127.0.0.1:8000"
& $Python @PythonArgs (Join-Path $ProjectRoot "server.py") --host 127.0.0.1 --port 8000
