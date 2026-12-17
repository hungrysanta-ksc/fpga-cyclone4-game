$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$task=if($env:GALAGA_OBJECTS){"objects"}else{"exercise"}
& $python -B -X utf8 "$PSScriptRoot/test_galaga1303.py" $task *> "$PSScriptRoot/../../probes/nes-window1303/test.log"
if ($LASTEXITCODE) {throw 'NROM gameplay, serial checkpoint or display test failed'}
