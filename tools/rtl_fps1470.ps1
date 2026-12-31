param([string[]]$Tasks=@('capture','idle','expand'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1470_TASKS){$Tasks=$env:NES1470_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1470.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1470/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1470 RTL failed'}
