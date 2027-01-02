Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/pins_review1468.py" @args *> "$PSScriptRoot/../../probes/nes-window1468/pins.log"
if($LASTEXITCODE){throw '1468 RTL failed'}
