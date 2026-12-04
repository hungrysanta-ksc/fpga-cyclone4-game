$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1107.py" @args
if ($LASTEXITCODE) {throw 'MMC6 gameplay or register test failed'}
