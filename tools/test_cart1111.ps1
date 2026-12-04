$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1111.py" @args
if ($LASTEXITCODE) {throw 'CNROM gameplay, loader or CHR bank test failed'}
