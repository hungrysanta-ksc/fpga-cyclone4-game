$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1389" "$env:NES1389_TRIAL/job.log"
$cases=$env:NES1389_CASES -split ' '
& $python -Bu "$PSScriptRoot/test_fps1389.py" $env:NES1389_TRIAL @cases *>> $log
if($LASTEXITCODE){throw 'Simulation failed'}
