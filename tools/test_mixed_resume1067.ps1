$ErrorActionPreference='Stop'
& "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" "$PSScriptRoot/test_cart_resume1059.py" 191 192
if($LASTEXITCODE){throw 'cartridge resume comparison failed'}
