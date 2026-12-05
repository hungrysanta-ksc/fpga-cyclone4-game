$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1117.py" @args
if ($LASTEXITCODE) {throw 'Mapper 195 gameplay, serial checkpoint or display test failed'}
