$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1333_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1333/$env:NES1333_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1333" "$env:NES1333_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1333.py" $env:NES1333_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'FME7 replay tests failed'}
