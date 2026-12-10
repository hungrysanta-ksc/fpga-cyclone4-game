$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/wide_cart1159.py" @args
if ($LASTEXITCODE) {throw 'Wide SPI replay failed'}
