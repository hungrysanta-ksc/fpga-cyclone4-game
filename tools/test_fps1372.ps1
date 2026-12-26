$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1372_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1372" "$env:NES1372_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1372.py" $env:NES1372_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
