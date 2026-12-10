$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1126.py" @args
if ($LASTEXITCODE) {throw 'NROM gameplay, serial checkpoint or display test failed'}
