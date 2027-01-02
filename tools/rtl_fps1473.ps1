param([string[]]$Tasks=@('bat'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1473_TASKS){$Tasks=$env:NES1473_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1473.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1473/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1473 RTL failed'}
