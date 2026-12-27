$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1433"
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
$env:PYTHONUTF8='1'
$test=if ($env:NES1433_COOL -eq '2') {'03'} elseif ($env:NES1433_COOL -eq '1') {'02'} else {'01'}
$additional=@()
if ($test -eq '02') {$additional+='--cool'}
if ($test -eq '03') {$additional=@('--cool','--prior-5503','02')}
& $python -Bu "$PSScriptRoot/pins_fps1433.py" $test @additional *> "$folder/pins-$test.log"
if ($LASTEXITCODE) {throw "PPU replay failed in pins-$test.log"}
