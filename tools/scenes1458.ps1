# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1458/scenes"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/scenes1458.py" @args *> "$folder/rtl.log"
    if ($LASTEXITCODE) {throw 'Cat restore failed'}
} finally {Pop-Location}
