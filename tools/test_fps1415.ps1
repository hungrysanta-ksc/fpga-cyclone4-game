$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1415_CASES -split ' ' | Where-Object { $_ })
$label=if($env:NES1415_LOG){$env:NES1415_LOG}else{'questa1415'}
if($label -notmatch '^[A-Za-z0-9_-]+$'){throw 'invalid test label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1415" "$label.log"
& $python -Bu "$PSScriptRoot/capture_fps1415.py" @cases *> $log
if ($LASTEXITCODE) {throw '1415 checks failed'}
