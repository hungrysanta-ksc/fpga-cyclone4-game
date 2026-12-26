$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1405" "batch.log"
& $python -Bu "$PSScriptRoot/lease_fps1405.py" clean *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
