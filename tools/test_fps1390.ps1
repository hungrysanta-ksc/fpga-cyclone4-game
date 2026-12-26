$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1390" "$env:NES1390_TRIAL/job.log"
$cases=$env:NES1390_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1390.py" $env:NES1390_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
