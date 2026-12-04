$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_exrom1095.py" @args
if($LASTEXITCODE){throw 'MMC5 IRQ test failed'}
