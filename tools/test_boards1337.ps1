$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1337_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1337/$env:NES1337_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1337" "$env:NES1337_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1337.py" $env:NES1337_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC4/190 replay tests failed'}
