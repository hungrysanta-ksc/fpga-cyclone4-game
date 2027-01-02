$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1480.py" pressure jump18 jump50 attack boat next *> "$PSScriptRoot/../../probes/nes-window1480/paired.log"
if($LASTEXITCODE){throw '1480 observer failed'}
