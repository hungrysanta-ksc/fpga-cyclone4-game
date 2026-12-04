param([ValidateSet("base","candidate")][string]$Version="candidate", [switch]$EdgesOnly)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 if($Version -eq 'candidate'){
  foreach($v in 'base','candidate'){
   & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from test_cart_resume1059 import run; run(192,mixed_boot=True,metal_memory=('$v'=='candidate'),slot_route='$v',slot_edge=True)"
   if($LASTEXITCODE){throw "Metal Max sprite window $v"}
  }
 }
 if($EdgesOnly){return}
 & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from test_cart_resume1059 import run; run(192,metal_title='$Version')"
 if($LASTEXITCODE){throw "Metal Max $Version"}
} finally {Pop-Location}
