$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1455/lagfight"
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/lagfight1455.py" rtl *> "$folder/rtl.log"
    if ($LASTEXITCODE) {throw 'Lagrange Point battle failed'}
} finally {Pop-Location}
