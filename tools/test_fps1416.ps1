$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1416_CASES -split ' ' | Where-Object { $_ })
$label=if($env:NES1416_LOG){$env:NES1416_LOG}else{'questa1416'}
if($label -notmatch '^[A-Za-z0-9_-]+$'){throw 'invalid test label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1416" "$label.log"
& $python -Bu "$PSScriptRoot/test_fps1416.py" @cases *> $log
if ($LASTEXITCODE) {throw '1416 checks failed'}
