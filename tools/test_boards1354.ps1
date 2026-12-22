$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1354_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1354/$env:NES1354_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1354" "$env:NES1354_TRIAL/sim-job.log"
$script=if ($cases -contains 'diff') {'diff_boards1354.py'} else {'test_boards1354.py'}
& $python -B "$PSScriptRoot/$script" $env:NES1354_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'Bandai 16 replay tests failed'}
