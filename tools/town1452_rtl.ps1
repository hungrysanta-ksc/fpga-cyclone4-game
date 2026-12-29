$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1452/town" "rtl.log"
$guard=Join-Path $PSScriptRoot 'guard_cart1452.ps1'
& $guard
Set-Location "$PSScriptRoot/.."
& $python -Bu -X utf8 "$PSScriptRoot/town1452_rtl.py" *> $log
if ($LASTEXITCODE) {throw 'Korean town replay failed'}
