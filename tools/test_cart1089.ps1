$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_cart1089.py" @args
if($LASTEXITCODE){throw 'SH2 256 KiB regression failed'}
