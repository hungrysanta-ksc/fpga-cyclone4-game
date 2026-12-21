$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1356_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1356/$env:NES1356_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1356" "$env:NES1356_TRIAL/sim-job.log"
$script='test_boards1356.py'
& $python -B "$PSScriptRoot/$script" $env:NES1356_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
