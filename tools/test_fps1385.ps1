$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1385" "$env:NES1385_TRIAL/job.log"
$cases=$env:NES1385_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1385.py" $env:NES1385_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
