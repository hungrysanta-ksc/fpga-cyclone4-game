$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1413_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1413" "$env:NES1413_LOG.log"
& $python -Bu "$PSScriptRoot/test_cart1413.py" @cases *> $log
if ($LASTEXITCODE) {throw '1413 replay failed'}
