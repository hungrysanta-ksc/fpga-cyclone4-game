$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1451/jbr" "run.log"
Set-Location "$PSScriptRoot/.."
& $python -Bu -X utf8 "$PSScriptRoot/jbr1451_test.py" $env:JBK_TRIAL *> $log
if ($LASTEXITCODE) {throw 'JBK replay failed'}
