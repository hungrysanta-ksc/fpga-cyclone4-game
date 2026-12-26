$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1403" "job.log"
& $python -Bu "$PSScriptRoot/test_fps1403.py" *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
