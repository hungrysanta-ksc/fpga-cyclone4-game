$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/thunder1480.py" rtl *> "$PSScriptRoot/../../probes/nes-window1480/thunder-rtl.log"
if($LASTEXITCODE){throw '1480 observer failed'}
