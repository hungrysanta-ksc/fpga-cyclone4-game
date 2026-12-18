$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$cases = @($env:NES1316_CASES -split ' ' | Where-Object { $_ })
& $python -B "$PSScriptRoot/test_boards1316.py" $env:NES1316_TRIAL @cases
if ($LASTEXITCODE) {throw 'MMC3 shared board tests failed'}
