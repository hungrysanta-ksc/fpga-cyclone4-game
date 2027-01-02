Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/recheck1466.py" @args *> "$PSScriptRoot/../../probes/nes-window1466/fixed.log"
if($LASTEXITCODE){throw '1466 RTL failed'}
