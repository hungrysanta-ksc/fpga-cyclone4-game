$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1116.py" @args
if ($LASTEXITCODE) {throw 'UxROM/TxSROM gameplay, serial checkpoint or display test failed'}
