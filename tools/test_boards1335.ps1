$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1335_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1335/$env:NES1335_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1335" "$env:NES1335_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1335.py" $env:NES1335_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
