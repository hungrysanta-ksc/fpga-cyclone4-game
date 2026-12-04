param([string]$Variant='lanes')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-mixed1068").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
foreach($mapper in 191,192){
 $b="$out/$Variant-$mapper"
 $job=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('mixed-owner-'+[guid]::NewGuid().ToString('N')))
 Push-Location $job.FullName
 try {
  & "$q/vlib.exe" work
  if($LASTEXITCODE){throw 'vlib'}
  'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
  & "$q/vlog.exe" -sv -mfcu "$b/rtl/regs_savestates.sv" imports.sv "$b/cart_nrom.sv" "$root/tests/nes-functional/mixed_irq1068_tb.sv" *> "$out/$Variant-irq-compile-$mapper.log"
  if($LASTEXITCODE){throw "IRQ compile $mapper"}
  $log="$out/$Variant-irq-$mapper.log"
  & "$q/vsim.exe" -c mixed_irq1068_tb -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
  if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $log -Pattern '^# PASS mixed MMC3 A12')){throw "IRQ $mapper"}
  Copy-Item -LiteralPath "$out/../nes-mixed1067/chr-$mapper.hex" -Destination chr.hex
  & "$q/vlog.exe" -sv '+define+TEST_M9K+TEST_SHARED_OWNER' "$b/nes_tile205.sv" "$b/nes_chr_snapshot.sv" "$b/nes_native_arbiter165.sv" "$b/nes_source_tile192.sv" "$root/tests/nes-functional/mixed_tile1067_tb.sv" "$root/tests/nes-functional/mixed_snapshot1067_tb.sv" "$root/tests/nes-functional/mixed_lanes1068_tb.sv" *> "$out/$Variant-compile-$mapper.log"
  if($LASTEXITCODE){throw "compile $mapper"}
  $log="$out/$Variant-lanes-$mapper.log"
  & "$q/vsim.exe" -c mixed_lanes1068_tb -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
  if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $log -Pattern '^# PASS lane')){throw "descriptor lanes $mapper"}
  & "$q/vlog.exe" -sv '+define+TEST_MIXED_PINS' "$b/nes_rom_loader.sv" "$root/tests/nes-functional/ff3_load_count_tb.sv" >> "$out/$Variant-compile-$mapper.log"
  if($LASTEXITCODE){throw 'loader compile'}
  $bytes=if($mapper -eq 191){655360}else{786432}
  $log="$out/$Variant-loader-$mapper.log"
  & "$q/vsim.exe" -c ff3_load_count_tb "-gBYTES=$bytes" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
  if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $log -Pattern "^# PASS FF3 loader $bytes")){throw "loader $mapper"}
  foreach($top in 'mixed_tile1067_tb','mixed_snapshot1067_tb'){
   $log="$out/$Variant-$top-$mapper.log"
   & "$q/vsim.exe" -c $top "-gMAPPER=$mapper" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
   if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $log -Pattern '^# PASS ')){throw "$top $mapper"}
  }
 } finally {Pop-Location}
}
