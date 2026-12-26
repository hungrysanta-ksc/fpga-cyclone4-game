$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1409_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1409" "$env:NES1409_LOG.log"
& $python -Bu "$PSScriptRoot/test_fps1409.py" @cases *> $log
if ($LASTEXITCODE) {throw '1409 replay failed'}
