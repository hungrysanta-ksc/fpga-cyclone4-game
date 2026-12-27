$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1426_CASES -split ' ' | Where-Object { $_ })
if($env:NES1426_LOG -notmatch '^[A-Za-z0-9_-]+$' -or !$cases.Count){throw 'missing cases or invalid log label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1426" "$env:NES1426_LOG.log"
& $python -Bu "$PSScriptRoot/test_cart1426.py" @cases *> $log
if ($LASTEXITCODE) {throw '1426 replay failed'}
