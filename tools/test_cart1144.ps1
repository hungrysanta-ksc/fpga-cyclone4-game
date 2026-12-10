$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1144.py" @args
if ($LASTEXITCODE) {throw 'Bandai gameplay, FCG or display test failed'}
