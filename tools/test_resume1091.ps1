$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
Push-Location $PSScriptRoot
try {
  & $py -B -c "from test_cart_resume1059 import run; run(1,sxrom='guarded')"
  if($LASTEXITCODE){throw '1091 checkpoint regression failed'}
} finally { Pop-Location }
