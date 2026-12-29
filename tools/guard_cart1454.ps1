$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1454/jbr" "guards.log"
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/guard_cart1454.py" @args *> $log
    if ($LASTEXITCODE) {throw 'JBK SPI or receipt test failed'}
} finally { Pop-Location }
