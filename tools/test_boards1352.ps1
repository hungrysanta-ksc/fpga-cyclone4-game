$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1352_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1352/$env:NES1352_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1352" "$env:NES1352_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1352.py" $env:NES1352_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC5 replay tests failed'}
