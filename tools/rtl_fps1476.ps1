param([string[]]$Tasks=@('boat-3-18-66','check-boat-18','next-4-14-130','check-next-14'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1476_TASKS){$Tasks=$env:NES1476_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1476.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1476/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1476 RTL failed'}
