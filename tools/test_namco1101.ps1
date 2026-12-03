$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -B "$PSScriptRoot/test_namco1101.py"
if ($LASTEXITCODE) {throw 'N163 checkpoint failed'}
& "$PSScriptRoot/loader_namco1101.ps1"
