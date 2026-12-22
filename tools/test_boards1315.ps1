$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1315_CASES -split ' ' | Where-Object { $_ })
& $python -B "$PSScriptRoot/test_boards1315.py" $env:NES1315_TRIAL @cases
if ($LASTEXITCODE) {throw 'MMC3 shared board tests failed'}
