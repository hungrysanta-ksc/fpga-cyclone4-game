$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1332_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1332/$env:NES1332_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1332" "$env:NES1332_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1332.py" $env:NES1332_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'VRC4 replay tests failed'}
