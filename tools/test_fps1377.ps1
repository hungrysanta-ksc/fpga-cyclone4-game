$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1377_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1377" "$env:NES1377_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1377.py" $env:NES1377_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
