$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from pathlib import Path; from test_cart_resume1059 import run; run(1,sxrom=True,user_slot=Path.home()/'Downloads/6f8906ad-80000-1a.nsv')"
 if($LASTEXITCODE){throw 'SXROM slot SPI test failed'}
}finally{Pop-Location}
