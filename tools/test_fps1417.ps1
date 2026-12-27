$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1417_CASES -split ' ' | Where-Object { $_ })
$label=if($env:NES1417_LOG){$env:NES1417_LOG}else{'questa1417'}
if($label -notmatch '^[A-Za-z0-9_-]+$'){throw 'invalid test label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1417" "$label.log"
& $python -Bu "$PSScriptRoot/test_fps1417.py" @cases *> $log
if ($LASTEXITCODE) {throw '1417 checks failed'}
