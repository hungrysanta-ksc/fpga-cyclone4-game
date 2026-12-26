$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1375_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1375" "$env:NES1375_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1375.py" $env:NES1375_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
