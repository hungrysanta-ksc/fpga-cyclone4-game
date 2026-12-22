$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1323_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1323/$env:NES1323_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1323" "$env:NES1323_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1323.py" $env:NES1323_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'Bandai replay tests failed'}
