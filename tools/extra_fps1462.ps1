$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/extra_fps1462.py" *> "$PSScriptRoot/../../probes/nes-window1462/extra.log"
if($LASTEXITCODE){throw '1462 RTL failed'}
