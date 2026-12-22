$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1362_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1362/$env:NES1362_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1362" "$env:NES1362_TRIAL/sim-job.log"
$script='test_boards1362.py'
& $python -B "$PSScriptRoot/$script" $env:NES1362_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'VRC replay tests failed'}
