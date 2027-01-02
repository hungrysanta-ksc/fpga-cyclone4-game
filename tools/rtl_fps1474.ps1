param([string[]]$Tasks=@('history','compact'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1474_TASKS){$Tasks=$env:NES1474_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1474.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1474/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1474 RTL failed'}
