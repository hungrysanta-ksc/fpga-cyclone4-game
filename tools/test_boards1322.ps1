$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1322_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1322/$env:NES1322_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1322" "$env:NES1322_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1322.py" $env:NES1322_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
