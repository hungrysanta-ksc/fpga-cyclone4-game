$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1453/town" "rtl.log"
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/town1453_rtl.py" *> $log
    if ($LASTEXITCODE) {throw 'Korean upward scroll replay failed'}
} finally {Pop-Location}
