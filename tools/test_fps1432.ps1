$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1432"
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
& $python -Bu "$PSScriptRoot/test_fps1432.py" *> "$folder/test.log"
if ($LASTEXITCODE) {throw "M5U restore test failed, see $folder/test.log"}
