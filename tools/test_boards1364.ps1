$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1364_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1364/$env:NES1364_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1364" "$env:NES1364_TRIAL/sim-job.log"
$script='test_boards1364.py'
& $python -B "$PSScriptRoot/$script" $env:NES1364_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'CS1 replay tests failed'}
