$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_fme1103.py" @args
if ($LASTEXITCODE) {throw 'gameplay test failed'}
