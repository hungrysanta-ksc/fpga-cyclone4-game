$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1128.py" @args
if ($LASTEXITCODE) {throw 'S1ROM gameplay, serial checkpoint or display test failed'}
