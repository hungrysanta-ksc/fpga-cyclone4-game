$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1365_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1365/$env:NES1365_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1365" "$env:NES1365_TRIAL/sim-job.log"
$script='test_boards1365.py'
& $python -B "$PSScriptRoot/$script" $env:NES1365_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MN4 replay tests failed'}
