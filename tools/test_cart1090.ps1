$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_cart1090.py"
if($LASTEXITCODE){throw 'SX16 restore failed'}
