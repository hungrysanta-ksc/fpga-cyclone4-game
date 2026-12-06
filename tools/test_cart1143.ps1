$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1143.py" @args
if ($LASTEXITCODE) {throw 'Bandai gameplay, BG grouping or display test failed'}
