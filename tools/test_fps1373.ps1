$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1373_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1373" "$env:NES1373_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1373.py" $env:NES1373_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
