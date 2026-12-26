$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1383" "$env:NES1383_JOB.log"
$cases=$env:NES1383_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1383.py" @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
