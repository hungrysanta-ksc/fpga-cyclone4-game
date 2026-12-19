$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1314_CASES -split ' ' | Where-Object { $_ })
& $python -B "$PSScriptRoot/test_boards1314.py" $env:NES1314_TRIAL @cases
if ($LASTEXITCODE) {throw 'MMC3 shared board tests failed'}
