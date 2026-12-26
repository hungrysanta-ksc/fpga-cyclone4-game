$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1410_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1410" "$env:NES1410_LOG.log"
& $python -Bu "$PSScriptRoot/test_fps1410.py" @cases *> $log
if ($LASTEXITCODE) {throw '1410 replay failed'}
