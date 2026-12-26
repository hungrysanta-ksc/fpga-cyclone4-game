$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1397" "$env:NES1397_TRIAL/job.log"
$cases=$env:NES1397_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1397.py" $env:NES1397_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
