$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1434"
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
& $python -Bu "$PSScriptRoot/pair_fps1434.py" *> "$folder/pair.log"
if ($LASTEXITCODE) {throw "M5U receipt test failed, see $folder/pair.log"}

if ((Test-Path -LiteralPath "$folder/partial44/pins.txt") -and !(Test-Path -LiteralPath "$folder/north/dqk-pins.txt")) {
    & $python -Bu "$PSScriptRoot/test_fps1434.py" --resume *> "$folder/resume.log"
    if ($LASTEXITCODE) {throw "M5U capture replay failed"}
}
