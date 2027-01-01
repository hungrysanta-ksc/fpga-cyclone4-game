$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1479.py" capture old shared *> "$PSScriptRoot/../../probes/nes-window1479/observer.log"
if($LASTEXITCODE){throw '1479 observer failed'}
