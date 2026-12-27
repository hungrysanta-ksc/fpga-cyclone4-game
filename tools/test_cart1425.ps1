$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1425_CASES -split ' ' | Where-Object { $_ })
if($env:NES1425_LOG -notmatch '^[A-Za-z0-9_-]+$' -or !$cases.Count){throw 'missing cases or invalid log label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1425" "$env:NES1425_LOG.log"
& $python -Bu "$PSScriptRoot/test_cart1425.py" @cases *> $log
if ($LASTEXITCODE) {throw '1425 replay failed'}
