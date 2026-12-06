$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1150.py" @args
if ($LASTEXITCODE) {throw 'VRC7b gameplay, loader or display test failed'}
