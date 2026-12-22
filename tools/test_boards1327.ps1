$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1327_CASES -split ' ' | Where-Object { $_ })
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/../../probes/nes-window1327/$env:NES1327_TRIAL"|Out-Null
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1327" "$env:NES1327_TRIAL/sim-job.log"
& $python -B "$PSScriptRoot/test_boards1327.py" $env:NES1327_TRIAL @cases *>> $log
if ($LASTEXITCODE) {throw 'AxROM/UxROM replay tests failed'}
