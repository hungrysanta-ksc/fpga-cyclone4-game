$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1380" "$env:NES1380_TRIAL/job.log"
$cases=$env:NES1380_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1380.py" $env:NES1380_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
