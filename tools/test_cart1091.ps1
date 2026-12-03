$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_cart1091.py" @args
if($LASTEXITCODE){throw 'ROM deadline comparison failed'}
