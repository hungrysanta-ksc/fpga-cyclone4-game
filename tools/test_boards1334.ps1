$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1334_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1334/$env:NES1334_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1334" "$env:NES1334_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1334.py" $env:NES1334_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'MMC1 replay tests failed'}
