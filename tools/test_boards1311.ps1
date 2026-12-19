$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$tests = if ($env:NES1311_IO_ONLY -eq '1') { 'loader','regs' } else { 'loader','regs','play' }
& $python -B "$PSScriptRoot/test_boards1311.py" $env:NES1311_TRIAL @tests
if ($LASTEXITCODE) {throw 'FCG consolidation test failed'}
