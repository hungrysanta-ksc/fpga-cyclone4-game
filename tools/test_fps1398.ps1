$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1398" "$env:NES1398_TRIAL/job.log"
$cases=$env:NES1398_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1398.py" $env:NES1398_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
