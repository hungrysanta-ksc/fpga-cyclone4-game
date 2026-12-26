$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu "$PSScriptRoot/lease_fps1381.py" *> "$PSScriptRoot/../../probes/nes-window1381/lease.log"
if($LASTEXITCODE){throw 'CHR test failed'}
