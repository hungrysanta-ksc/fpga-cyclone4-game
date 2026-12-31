Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_cart1464.py" *> "$PSScriptRoot/../../probes/nes-window1464/rtl.log"
if($LASTEXITCODE){throw '1464 RTL failed'}
