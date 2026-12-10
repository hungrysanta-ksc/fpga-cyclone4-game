$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/loader_cart1102.py"
if ($LASTEXITCODE) {throw 'loader / response test failed'}
