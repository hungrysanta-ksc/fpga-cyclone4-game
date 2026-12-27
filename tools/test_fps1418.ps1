$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1418_CASES -split ' ' | Where-Object { $_ })
$label=if($env:NES1418_LOG){$env:NES1418_LOG}else{'questa1418'}
if($label -notmatch '^[A-Za-z0-9_-]+$'){throw 'invalid test label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1418" "$label.log"
& $python -Bu "$PSScriptRoot/test_fps1418.py" @cases *> $log
if ($LASTEXITCODE) {throw '1418 checks failed'}
