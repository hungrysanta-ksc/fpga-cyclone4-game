$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1360_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1360/$env:NES1360_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1360" "$env:NES1360_TRIAL/sim-job.log"
$script=if($env:NES1360_TRIAL -eq 'base'){'test_boards1360.py'}else{'verify_boards1360.py'}
& $python -B "$PSScriptRoot/$script" $env:NES1360_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC5 replay tests failed'}
