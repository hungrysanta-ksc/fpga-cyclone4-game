param([string[]]$Tasks=@('2220'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1471_TASKS){$Tasks=$env:NES1471_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1471.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1471/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1471 RTL failed'}
