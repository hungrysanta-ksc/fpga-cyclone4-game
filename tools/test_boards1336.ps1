$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1336_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1336/$env:NES1336_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1336" "$env:NES1336_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1336.py" $env:NES1336_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'SXROM replay tests failed'}
