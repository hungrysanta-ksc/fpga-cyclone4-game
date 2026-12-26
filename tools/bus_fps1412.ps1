$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1412" "return.log"
& $python -Bu "$PSScriptRoot/bus_fps1412.py" *>> $log
if($LASTEXITCODE){throw 'SPI playback failed'}
