$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1454/path" "rtl.log"
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/path1454_rtl.py" *> $log
    if ($LASTEXITCODE) {throw 'Korean Talk EXRAM comparison failed'}
} finally {Pop-Location}
