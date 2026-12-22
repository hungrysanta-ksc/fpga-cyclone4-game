$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1342_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1342/$env:NES1342_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1342" "$env:NES1342_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1342.py" $env:NES1342_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'CNROM/Color Dreams replay tests failed'}
