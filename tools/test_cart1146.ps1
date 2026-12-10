$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1146.py" @args
if ($LASTEXITCODE) {throw 'MMC1/Color Dreams gameplay, loader or display test failed'}
