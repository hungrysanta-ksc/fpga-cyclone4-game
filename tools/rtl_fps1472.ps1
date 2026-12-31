param([string[]]$Tasks=@('boat'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1472_TASKS){$Tasks=$env:NES1472_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1472.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1472/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1472 RTL failed'}
