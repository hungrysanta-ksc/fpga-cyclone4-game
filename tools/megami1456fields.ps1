# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1456/megami"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/megami1456.py" capture *> "$folder/capture.log"
    if ($LASTEXITCODE) {throw 'DDS capture failed'}
} finally {Pop-Location}
