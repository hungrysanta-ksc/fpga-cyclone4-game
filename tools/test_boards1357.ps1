$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1357_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1357/$env:NES1357_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1357" "$env:NES1357_TRIAL/sim-job.log"
$script='test_boards1357.py'
& $python -B "$PSScriptRoot/$script" $env:NES1357_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'Bandai replay tests failed'}
