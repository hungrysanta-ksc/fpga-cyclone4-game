$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1321_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1321/$env:NES1321_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1321" "$env:NES1321_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1321.py" $env:NES1321_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'G.I. Joe replay tests failed'}
