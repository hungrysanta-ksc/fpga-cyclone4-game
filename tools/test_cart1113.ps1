$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1113.py" @args
if ($LASTEXITCODE) {throw 'ExROM gameplay, serial checkpoint or display test failed'}
