$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1359_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1359/$env:NES1359_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1359" "$env:NES1359_TRIAL/sim-job.log"
$script='test_boards1359.py'
& $python -B "$PSScriptRoot/$script" $env:NES1359_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC5 replay tests failed'}
