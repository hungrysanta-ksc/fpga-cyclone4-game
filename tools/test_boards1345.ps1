$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1345_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1345/$env:NES1345_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1345" "$env:NES1345_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1345.py" $env:NES1345_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC5 replay tests failed'}
