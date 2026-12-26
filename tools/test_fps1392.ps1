$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1392" "$env:NES1392_TRIAL/job.log"
$cases=$env:NES1392_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1392.py" $env:NES1392_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
