$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1386" "$env:NES1386_TRIAL/job.log"
$cases=$env:NES1386_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1386.py" $env:NES1386_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
