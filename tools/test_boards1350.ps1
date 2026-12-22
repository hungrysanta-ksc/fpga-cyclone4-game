$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1350_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1350/$env:NES1350_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1350" "$env:NES1350_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1350.py" $env:NES1350_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'VRC4 replay tests failed'}
