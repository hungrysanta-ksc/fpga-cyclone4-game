$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
  & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B test_exrom1072.py
  if ($LASTEXITCODE) {throw "MMC5 comparison failed"}
} finally {Pop-Location}
