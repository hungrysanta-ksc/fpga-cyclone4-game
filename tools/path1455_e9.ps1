$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1455/path" "rtl.log"
Push-Location "$PSScriptRoot/.."
try {
  & $python -Bu -X utf8 "$PSScriptRoot/path1455_e9.py" --arm *> $log
  if ($LASTEXITCODE) {throw '1454 E9 parser test failed'}
} finally {Pop-Location}
