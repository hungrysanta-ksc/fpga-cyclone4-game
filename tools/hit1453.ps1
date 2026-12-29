$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1453/hit"
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
Set-Location (Resolve-Path "$PSScriptRoot/..")
& $python -Bu "$PSScriptRoot/hit1453.py" rtl 918 1238 1406 *> "$folder/run.log"
if ($LASTEXITCODE) {throw "M5U restore test failed, see $folder/run.log"}
