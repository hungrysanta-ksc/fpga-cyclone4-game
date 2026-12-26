$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1379" "$env:NES1379_TRIAL/job.log"
$cases=$env:NES1379_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1379.py" $env:NES1379_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
