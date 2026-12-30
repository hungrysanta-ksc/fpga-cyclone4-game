$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1457/port"
[System.IO.Directory]::CreateDirectory($folder) | Out-Null
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/port1457.py" *> "$folder/port.log"
    if ($LASTEXITCODE) {throw 'DDS SPI test failed'}
} finally {Pop-Location}
