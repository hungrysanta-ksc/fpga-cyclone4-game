$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1136.py" @args
if ($LASTEXITCODE) {throw 'SUROM/MMC5 gameplay, serial checkpoint or display test failed'}
