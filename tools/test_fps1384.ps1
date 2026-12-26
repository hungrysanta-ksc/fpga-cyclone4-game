$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1384" "$env:NES1384_JOB.log"
$cases=$env:NES1384_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1384.py" @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
