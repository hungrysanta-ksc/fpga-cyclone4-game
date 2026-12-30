# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1456/megami"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/megami1456.py" e9 1455 *> "$folder/e9.log"
    if ($LASTEXITCODE) {throw 'DDS E9 validation failed'}
} finally {Pop-Location}
