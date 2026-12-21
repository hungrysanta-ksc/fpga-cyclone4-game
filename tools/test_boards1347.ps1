$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1347_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1347/$env:NES1347_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1347" "$env:NES1347_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1347.py" $env:NES1347_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
