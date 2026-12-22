$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1320_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1320" "$env:NES1320_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1320.py" $env:NES1320_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3/TxSROM shared board tests failed'}
