$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1408_CASES -split ' ' | Where-Object { $_ })
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1408" "$env:NES1408_LOG.log"
& $python -Bu "$PSScriptRoot/test_fps1408.py" @cases *> $log
if ($LASTEXITCODE) {throw '1408 replay failed'}
