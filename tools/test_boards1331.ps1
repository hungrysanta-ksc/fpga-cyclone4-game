$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1331_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1331/$env:NES1331_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1331" "$env:NES1331_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1331.py" $env:NES1331_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
