$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1376_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1376" "$env:NES1376_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1376.py" $env:NES1376_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
