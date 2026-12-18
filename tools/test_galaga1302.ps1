$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$task=if($env:GALAGA_OBJECTS){"objects"}else{"exercise","objects"}
& $python -B -X utf8 "$PSScriptRoot/test_galaga1302.py" $task *> "$PSScriptRoot/../../probes/nes-window1302/test.log"
if ($LASTEXITCODE) {throw 'NROM gameplay, serial checkpoint or display test failed'}
