$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1339_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1339/$env:NES1339_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1339" "$env:NES1339_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1339.py" $env:NES1339_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'SH2 replay tests failed'}
