$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1109.py" @args
if ($LASTEXITCODE) {throw 'MMC1 gameplay or WRAM test failed'}
