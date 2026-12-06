$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1142.py" @args
if ($LASTEXITCODE) {throw 'Bandai gameplay, serial checkpoint or display test failed'}
