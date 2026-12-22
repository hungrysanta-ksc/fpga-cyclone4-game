$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1338_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1338/$env:NES1338_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1338" "$env:NES1338_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1338.py" $env:NES1338_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC5 replay tests failed'}
