$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1317_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1317" "$env:NES1317_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1317.py" $env:NES1317_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'Mapper 195 shared board tests failed'}
