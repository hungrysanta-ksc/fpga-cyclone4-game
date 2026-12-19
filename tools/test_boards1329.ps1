$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1329_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1329/$env:NES1329_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1329" "$env:NES1329_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1329.py" $env:NES1329_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC1 replay tests failed'}
