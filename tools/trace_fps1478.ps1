$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/trace_fps1478.py" *> "$PSScriptRoot/../../probes/nes-window1478/observer.log"
if($LASTEXITCODE){throw '1478 observer failed'}
