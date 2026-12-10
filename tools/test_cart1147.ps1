$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1147.py" @args
if ($LASTEXITCODE) {throw 'AxROM gameplay, loader or display test failed'}
