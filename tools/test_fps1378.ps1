$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$log=Join-Path "$PSScriptRoot/../../probes/nes-window1378" 'sample.log'
Push-Location $PSScriptRoot
try {
  & $python -Bu -c "import test_fps1370 as t; from prepare_fps1378 import OUT,OLD,TREE,shutil; root=OUT/'sample'; shutil.copytree(OLD/'fit01'/TREE,root/TREE,dirs_exist_ok=True); [t.sample(root,'u'+str(i),1) for i in [2955,2940,2910,2895,2880]]" *>> $log
  if($LASTEXITCODE){throw 'MXR sample failed'}
} finally {Pop-Location}
