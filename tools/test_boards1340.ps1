$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1340_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1340/$env:NES1340_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1340" "$env:NES1340_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1340.py" $env:NES1340_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'AxROM/UxROM replay tests failed'}
