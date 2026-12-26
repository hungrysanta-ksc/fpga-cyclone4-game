$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1394" "$env:NES1394_TRIAL/job.log"
$cases=$env:NES1394_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1394.py" $env:NES1394_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
