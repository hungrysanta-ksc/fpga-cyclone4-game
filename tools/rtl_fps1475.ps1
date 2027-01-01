param([string[]]$Tasks=@('check-jump50-1'))
Set-Location (Split-Path $PSScriptRoot)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($env:NES1475_TASKS){$Tasks=$env:NES1475_TASKS.Split(',')}
& $python -Bu -X utf8 "$PSScriptRoot/rtl_fps1475.py" @Tasks *> "$PSScriptRoot/../../probes/nes-window1475/rtl-$($Tasks[0]).log"
if($LASTEXITCODE){throw '1475 RTL failed'}
