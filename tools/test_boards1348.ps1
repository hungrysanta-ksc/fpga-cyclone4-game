$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1348_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1348/$env:NES1348_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1348" "$env:NES1348_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1348.py" $env:NES1348_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC3 replay tests failed'}
