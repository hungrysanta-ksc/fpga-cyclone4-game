# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1482.py" 432 433 434 435 465 470 482 500 *> "$PSScriptRoot/../../probes/nes-window1482/focus.log"
if($LASTEXITCODE){throw '1482 M36 replay failed'}
