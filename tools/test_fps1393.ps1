$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1393" "$env:NES1393_TRIAL/job.log"
$cases=$env:NES1393_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1393.py" $env:NES1393_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
