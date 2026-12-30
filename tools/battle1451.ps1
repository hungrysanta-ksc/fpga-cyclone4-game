$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1451/battle"
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
Set-Location (Resolve-Path "$PSScriptRoot/..")
& $python -Bu "$PSScriptRoot/battle1451.py" rtl *> "$folder/run.log"
if ($LASTEXITCODE) {throw "M5U restore test failed, see $folder/run.log"}
