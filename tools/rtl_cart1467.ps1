Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_cart1467.py" @args *> "$PSScriptRoot/../../probes/nes-window1467/rtl.log"
if($LASTEXITCODE){throw '1467 RTL failed'}
