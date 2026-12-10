$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1118.py" @args
if ($LASTEXITCODE) {throw 'VRC2a/VRC4d gameplay, serial checkpoint or display test failed'}
