$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1124.py" @args
if ($LASTEXITCODE) {throw 'FME-7 gameplay, serial checkpoint or display test failed'}
