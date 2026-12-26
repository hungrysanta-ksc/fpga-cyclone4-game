$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases=$env:NES1370_CASES -split ' '
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1370" "$env:NES1370_TRIAL/sim-job.log"
& $python -Bu "$PSScriptRoot/test_fps1370.py" $env:NES1370_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'MXR ROM service replay failed'}
