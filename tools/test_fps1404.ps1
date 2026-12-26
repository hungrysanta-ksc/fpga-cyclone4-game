$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1404" "job.log"
& $python -Bu "$PSScriptRoot/test_fps1404.py" *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
