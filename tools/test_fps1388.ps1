$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1388" "$env:NES1388_TRIAL/job.log"
$cases=$env:NES1388_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1388.py" $env:NES1388_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
