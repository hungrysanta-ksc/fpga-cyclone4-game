$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 $failed=@()
 foreach($mapper in 191,192){
  & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from test_cart_resume1059 import run; run($mapper,mixed_boot=True)"
  if($LASTEXITCODE){$failed+=$mapper}
 }
 if($failed.Count){throw "Cold boot failed for mapper(s) $failed"}
} finally {Pop-Location}
