$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1328_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1328/$env:NES1328_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1328" "$env:NES1328_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1328.py" $env:NES1328_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'AxROM/UxROM replay tests failed'}
