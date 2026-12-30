$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/isolation_fps1463.py" *> "$PSScriptRoot/../../probes/nes-window1463/isolation.log"
if($LASTEXITCODE){throw '1463 RTL failed'}
