# SPDX-License-Identifier: MIT
# Called only inside the project's temporary Questa FLOAT wrapper.
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/stage_nes_slots1300.py" gameplay
if ($LASTEXITCODE) {throw 'M4B gameplay, SAVE/STOP/LOAD or capture test failed'}
