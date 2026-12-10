$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1134.py" @args
if ($LASTEXITCODE) {throw 'RAM carts gameplay, serial checkpoint or display test failed'}
