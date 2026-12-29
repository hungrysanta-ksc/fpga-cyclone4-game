$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1445_CASES -split ' ' | Where-Object { $_ })
if($env:NES1445_LOG -notmatch '^[A-Za-z0-9_-]+$' -or !$cases.Count){throw 'missing cases or invalid log label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1445" "$env:NES1445_LOG.log"
& $python -Bu "$PSScriptRoot/test_cart1445.py" @cases *> $log
if ($LASTEXITCODE) {throw '1445 replay failed'}
