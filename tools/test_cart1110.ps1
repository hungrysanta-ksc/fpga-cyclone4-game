$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1110.py" @args
if ($LASTEXITCODE) {throw 'UxROM gameplay, loader or CHR RAM test failed'}
