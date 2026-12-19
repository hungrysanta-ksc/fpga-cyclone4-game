$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1324_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1324/$env:NES1324_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1324" "$env:NES1324_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1324.py" $env:NES1324_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'Taito replay tests failed'}
