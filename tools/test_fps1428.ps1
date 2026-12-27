$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1428" 'status.log'
& $python -Bu "$PSScriptRoot/status_fps1428.py" *> $log
if ($LASTEXITCODE) {throw 'CS1 status check failed'}
