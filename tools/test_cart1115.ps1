$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1115.py" @args
if ($LASTEXITCODE) {throw 'MMC1/MMC3 gameplay, serial checkpoint or display test failed'}
