$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1427_CASES -split ' ' | Where-Object { $_ })
if($env:NES1427_LOG -notmatch '^[A-Za-z0-9_-]+$' -or !$cases.Count){throw 'missing cases or invalid log label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1427" "$env:NES1427_LOG.log"
& $python -Bu "$PSScriptRoot/test_fps1427.py" @cases *> $log
if ($LASTEXITCODE) {throw '1427 replay failed'}
