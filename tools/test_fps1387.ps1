$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1387" "$env:NES1387_TRIAL/job.log"
$cases=$env:NES1387_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1387.py" $env:NES1387_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
