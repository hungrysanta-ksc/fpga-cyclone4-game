$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1145.py" @args
if ($LASTEXITCODE) {throw 'UxROM gameplay, loader or display test failed'}
