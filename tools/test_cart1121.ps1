$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1121.py" @args
if ($LASTEXITCODE) {throw 'Mapper 12 gameplay, serial checkpoint or display test failed'}
