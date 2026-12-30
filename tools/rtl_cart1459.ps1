$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_cart1459.py" *> "$PSScriptRoot/../../probes/nes-window1459/rtl.log"
if($LASTEXITCODE){throw '1459 RTL failed'}
