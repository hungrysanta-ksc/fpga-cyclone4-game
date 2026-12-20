$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1343_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1343/$env:NES1343_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1343" "$env:NES1343_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1343.py" $env:NES1343_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'CNROM/Color Dreams replay tests failed'}
