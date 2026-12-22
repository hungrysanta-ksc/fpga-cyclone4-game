$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1312_CASES -split ' ' | Where-Object { $_ })
& $python -B "$PSScriptRoot/test_boards1312.py" $env:NES1312_TRIAL @cases
if ($LASTEXITCODE) {throw 'MMC3 shared board tests failed'}
