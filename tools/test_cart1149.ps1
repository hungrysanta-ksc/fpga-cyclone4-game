$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1149.py" @args
if ($LASTEXITCODE) {throw 'VRC4b gameplay, loader or display test failed'}
