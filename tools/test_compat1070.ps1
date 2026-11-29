param([ValidateSet('Edges','Slot','Title','Raster')][string]$Suite='Edges')
$ErrorActionPreference='Stop'
Push-Location (Resolve-Path "$PSScriptRoot/..")
try {
 if($Suite -eq 'Raster'){
   $bin='C:/altera_standard/25.1std/questa_fse/win64'
   $out=(Resolve-Path '../probes/nes-compat1070').Path
   $test=(Resolve-Path 'tests/nes-functional/left_masks1070_tb.sv').Path
   $work=New-Item -ItemType Directory (Join-Path $env:TEMP ('nes1070-'+[guid]::NewGuid()))
   Push-Location $work
   try {
     & "$bin/vlib.exe" work
     if($LASTEXITCODE){throw 'vlib'}
     & "$bin/vlog.exe" -sv "$out/board-1/nes_native_raster181.sv" "$out/board-1/nes_patch_rows181.sv" "$out/board-1/nes_patch_capture181.sv" $test *> "$out/window-compile.log"
     if($LASTEXITCODE){throw 'vlog'}
     & "$bin/vsim.exe" -c left_masks1070_tb -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/left_masks1070_tb.log"
     if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/left_masks1070_tb.log" -Pattern 'PASS all four')){throw 'raster capture'}
   } finally { Pop-Location }
   return
 }
 $py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
 $setup="import sys;sys.path.insert(0,'tools');from test_cart_resume1059 import run;"
 $run=@{
   Edges="kw=dict(mixed_boot=True,metal_memory=True,slot_route='candidate',slot_edge=True);run(192,cpu_board='base',**kw);run(192,cpu_board='candidate',**kw)"
   Slot="run(192,mixed_boot=True,metal_memory=True,slot_route='candidate',cpu_board='candidate')"
   Title="run(1,zelda=2,opening=True,title_fix=True,bombliss=True)"
 }
 & $py -B -c ($setup+$run[$Suite])
 if($LASTEXITCODE){throw "1070 $Suite failed"}
} finally {Pop-Location}
