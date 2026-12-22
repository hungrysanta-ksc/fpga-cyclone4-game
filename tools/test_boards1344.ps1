$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1344_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1344/$env:NES1344_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1344" "$env:NES1344_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1344.py" $env:NES1344_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'AxROM/UxROM replay tests failed'}
