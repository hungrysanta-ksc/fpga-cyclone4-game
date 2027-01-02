# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1482.py" 486 494 497 498 *> "$PSScriptRoot/../../probes/nes-window1483/focus.log"
if($LASTEXITCODE){throw '1483 M36 replay failed'}
