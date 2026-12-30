$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1461.py" *> "$PSScriptRoot/../../probes/nes-window1461/rtl.log"
if($LASTEXITCODE){throw '1461 RTL failed'}
