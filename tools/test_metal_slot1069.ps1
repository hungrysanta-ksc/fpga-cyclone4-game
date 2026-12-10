$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-compat1069").Path
$b="$out/board-192"
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('metal-slot-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
 & "$q/vlib.exe" work
 'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
 & "$q/vlog.exe" -sv -mfcu "$b/rtl/regs_savestates.sv" imports.sv "$b/cart_nrom.sv" "$b/nes_local_memory.sv" "$b/nes_native_ciram165.sv" "$b/nes_checkpoint_memory.sv" "$root/tests/nes-functional/mixed1067_tb.sv" *> "$out/slot-mapper-compile.log"
 if($LASTEXITCODE){throw 'slot mapper compile'}
 & "$q/vlog.exe" -sv "$b/nes_native_raster181.sv" "$b/nes_patch_rows181.sv" "$b/nes_patch_capture181.sv" "$root/tests/nes-functional/metal_clip1069_tb.sv" *> "$out/clip-compile.log"
 if($LASTEXITCODE){throw 'clip compile'}
 & "$q/vsim.exe" -c metal_clip1069_tb -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/clip.log"
 if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/clip.log" -Pattern '^# PASS backdrop')){throw 'left clip'}
 Copy-Item -LiteralPath "$out/metal-slot-cart.trace" -Destination trace.txt
 & "$q/vsim.exe" -c mixed1067_tb -gMAPPER=192 -gEXPECTED_READS=1200 '+trace=trace.txt' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/slot-mapper.log"
 if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/slot-mapper.log" -Pattern '^# PASS mapper=192')){throw 'saved scene CHR addresses'}
} finally {Pop-Location}
Push-Location $PSScriptRoot
try {
 foreach ($v in 'base','candidate'){
  & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from test_cart_resume1059 import run; run(192,mixed_boot=True,metal_memory=('$v'=='candidate'),slot_route='$v')"
  if($LASTEXITCODE){throw "slot $v"}
 }
} finally {Pop-Location}
& "$PSScriptRoot/test_metal1069.ps1" -Version candidate
