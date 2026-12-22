$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1361_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1361/$env:NES1361_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1361" "$env:NES1361_TRIAL/sim-job.log"
$script='test_boards1361.py'
& $python -B "$PSScriptRoot/$script" $env:NES1361_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
