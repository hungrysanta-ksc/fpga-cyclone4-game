$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1319_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1319" "$env:NES1319_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1319.py" $env:NES1319_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3/TxSROM shared board tests failed'}
