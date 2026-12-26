$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1391" "$env:NES1391_TRIAL/job.log"
$cases=$env:NES1391_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1391.py" $env:NES1391_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
