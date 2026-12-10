$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_cart1153.py" @args
if ($LASTEXITCODE) {throw 'MMC5 gameplay, loader or display test failed'}
