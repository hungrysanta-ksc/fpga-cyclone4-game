$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1414_CASES -split ' ' | Where-Object { $_ })
$label=if($env:NES1414_LOG){$env:NES1414_LOG}else{'questa1414'}
if($label -notmatch '^[A-Za-z0-9_-]+$'){throw 'invalid test label'}
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1414" "$label.log"
& $python -Bu "$PSScriptRoot/test_fps1414.py" @cases *> $log
if ($LASTEXITCODE) {throw '1414 checks failed'}
