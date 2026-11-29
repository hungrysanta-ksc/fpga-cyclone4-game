$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-compat1069").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$job=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('compat1069-'+[guid]::NewGuid().ToString('N')))
Push-Location $job.FullName
function Sim($top,$log,$params){
 & "$q/vsim.exe" -c $top @params -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$log.log"
 if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/$log.log" -Pattern '^# PASS ')){throw $log}
}
try {
 & "$q/vlib.exe" work
 $b="$out/board-192"
 & "$q/vlog.exe" -sv "$b/nes_rom_service.sv" "$root/rtl/nes_sprite_wait1069.sv" "$root/tests/nes-functional/metal_boundary1069_tb.sv" *> "$out/compile-boundary.log"
 if($LASTEXITCODE){throw 'boundary compile'}
 Sim metal_boundary1069_tb boundary @()
 & "$q/vlog.exe" -sv '+define+TEST_M9K+TEST_SHARED_OWNER' "$b/nes_chr_snapshot.sv" "$root/tests/nes-functional/mixed_snapshot1067_tb.sv" *> "$out/compile-snapshot.log"
 if($LASTEXITCODE){throw 'snapshot compile'}
 Sim mixed_snapshot1067_tb snapshot @('-gMAPPER=192')
 foreach($mapper in 4,1){
  $b="$out/board-$mapper"
  'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
  & "$q/vlog.exe" -sv -mfcu "$b/rtl/regs_savestates.sv" imports.sv "$b/cart_nrom.sv" "$root/tests/nes-functional/mixed1067_tb.sv" *> "$out/compile-cart-$mapper.log"
  if($LASTEXITCODE){throw "cart $mapper"}
  Copy-Item -LiteralPath "$out/../nes-mixed1067/cart-$mapper.trace" -Destination trace.txt
  Sim mixed1067_tb "pins-$mapper" @("-gMAPPER=$mapper",'+trace=trace.txt')
  & "$q/vlog.exe" -sv '+define+TEST_MIXED_PINS' "$b/nes_rom_loader.sv" "$root/tests/nes-functional/ff3_load_count_tb.sv" *> "$out/compile-load-$mapper.log"
  if($LASTEXITCODE){throw "loader $mapper"}
  $bytes=if($mapper -eq 4){262144}else{131072}
  Sim ff3_load_count_tb "load-$mapper" @("-gBYTES=$bytes",'-gPRG_BYTES=131072')
 }
} finally {Pop-Location}
Push-Location $PSScriptRoot
try {
 & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B -c "from test_cart_resume1059 import run; run(192,mixed_boot=True,metal_memory=True)"
 if($LASTEXITCODE){throw "Metal Max physical ROM boot"}
} finally {Pop-Location}
& "$PSScriptRoot/test_metal1069.ps1" -Version base
