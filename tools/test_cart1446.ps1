$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1446_CASES -split ' ' | Where-Object { $_ })
if($env:NES1446_LOG -notmatch '^[A-Za-z0-9_-]+$' -or !$cases.Count){throw 'missing cases or invalid log label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1446" "$env:NES1446_LOG.log"
& $python -Bu "$PSScriptRoot/test_cart1446.py" @cases *> $log
if ($LASTEXITCODE) {throw '1446 replay failed'}
