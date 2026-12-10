$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-mixed1067").Path
$base=(Resolve-Path "$root/../probes/nes-pair1054/board-ram").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
foreach($mapper in 191,192,4,1){
 $job=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('mixed-'+[guid]::NewGuid().ToString('N')))
 Push-Location $job.FullName
 try {
  & "$q/vlib.exe" work
  if($LASTEXITCODE){throw 'vlib'}
  'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
  $files=@("$base/rtl/regs_savestates.sv",'imports.sv',"$out/pins-$mapper/cart_nrom.sv")
  if($mapper -in 191,192){$files+=@("$base/nes_local_memory.sv","$base/nes_native_ciram165.sv","$out/pins-$mapper/nes_checkpoint_memory.sv")}
  & "$q/vlog.exe" -sv -mfcu @files "$root/tests/nes-functional/mixed1067_tb.sv" *> "$out/compile-$mapper.log"
  if($LASTEXITCODE){throw "compile $mapper"}
  Copy-Item -LiteralPath "$out/cart-$mapper.trace" -Destination trace.txt
  & "$q/vsim.exe" -c mixed1067_tb "-gMAPPER=$mapper" '+trace=trace.txt' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/rtl-$mapper.log"
  if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/rtl-$mapper.log" -Pattern "^# PASS mapper=$mapper ")){throw "mapper $mapper"}
  if($mapper -in 191,192){
   $b="$out/board-$mapper"
   & "$q/vlog.exe" -sv "$b/nes_tile205.sv" "$b/nes_chr_snapshot.sv" "$b/nes_native_arbiter165.sv" "$b/nes_source_tile192.sv" "$root/tests/nes-functional/mixed_tile1067_tb.sv" *> "$out/tile-compile-$mapper.log"
   if($LASTEXITCODE){throw "tile compile $mapper"}
   Copy-Item -LiteralPath "$out/chr-$mapper.hex" -Destination chr.hex
   & "$q/vsim.exe" -c mixed_tile1067_tb "-gMAPPER=$mapper" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/tile-$mapper.log"
   if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/tile-$mapper.log" -Pattern "^# PASS mixed tile mapper=$mapper ")){throw "tile $mapper"}
   & "$q/vlog.exe" -sv '+define+TEST_M9K' "$root/rtl/nes_mixed_snapshot1067.sv" "$root/tests/nes-functional/mixed_tile1067_tb.sv" "$root/tests/nes-functional/mixed_snapshot1067_tb.sv" *> "$out/shadow-compile-$mapper.log"
   if($LASTEXITCODE){throw "M9K compile $mapper"}
   foreach($top in 'mixed_tile1067_tb','mixed_snapshot1067_tb'){
    $log="$out/shadow-$top-$mapper.log"
    & "$q/vsim.exe" -c $top "-gMAPPER=$mapper" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
    if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $log -Pattern "^# PASS ")){throw "$top $mapper"}
   }
  }
 } finally {Pop-Location}
}
