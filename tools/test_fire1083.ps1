# Run as the AfterSmokeScript of the existing Questa FLOAT wrapper.
param([switch]$FullSlot,[switch]$BattleTapeOnly)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-fire1083").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=[IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('battle-fetch-'+[guid]::NewGuid().ToString('N'))))
$rom=[IO.File]::ReadAllBytes("$env:USERPROFILE/Downloads/test/Fire Emblem v43 (K).nes")
$chr=[byte[]]::new(131072)
[Array]::Copy($rom,524304,$chr,0,$chr.Length)
[IO.File]::WriteAllBytes("$($work.FullName)/chr.bin",$chr)
Push-Location $work.FullName
try {
 & "$q/vlib.exe" work
 if($LASTEXITCODE){throw 'vlib'}
 Set-Content -Encoding ascii -LiteralPath imports.sv -Value 'import regs_savestates::*;'
 if($BattleTapeOnly) {
  $board="$out/board"
  Copy-Item -LiteralPath "$out/battle-map.tsv" -Destination battle.chr
  & "$q/vlog.exe" -mfcu -sv "$board/rtl/regs_savestates.sv" imports.sv "$board/cart_nrom.sv" "$repo/tests/nes-functional/fire1081_chapter.sv" *> "$out/route-compile.log"
  if($LASTEXITCODE){throw 'battle route compile'}
  & "$q/vsim.exe" -c fire1081_chapter '+battle' '+trace=battle.chr' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/route-map.log"
  if($LASTEXITCODE -or !(Select-String -LiteralPath "$out/route-map.log" -SimpleMatch '# PASS Fire Emblem battle map' -Quiet)){throw 'battle route replay'}
  return
 }
 $editions=1082,1083
 foreach($edition in $editions) {
  $board="$repo/../probes/nes-fire$edition/board"
  & "$q/vlog.exe" -mfcu -sv "$board/rtl/regs_savestates.sv" imports.sv "$board/cart_nrom.sv" "$board/nes_rom_physical.sv" "$board/nes_rom_service.sv" "$board/nes_native_arbiter165.sv" "$repo/tests/nes-functional/fire1083_battle_fetch.sv" *> "$out/edge-compile-$edition.log"
  if($LASTEXITCODE){throw "edge compile $edition"}
  foreach($phase in 'phase1','phase2') {
   foreach($delay in -1,0,3,5,6,7) {
    $file="$out/edge-$edition-$phase-$delay.log"
    $args1083=@('-c','fire1083_battle_fetch','+chr=chr.bin',"+delay=$delay","+$phase")
    if($edition -eq 1083){$args1083+='+fixed'}
    & "$q/vsim.exe" @args1083 -do 'onerror {quit -code 1}; run -all; quit -f' *> $file
    if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath $file -SimpleMatch '# Errors: 0,') -or !(Select-String -Quiet -LiteralPath $file -SimpleMatch '# EDGE ')){throw "edge $edition $phase $delay"}
   }
  }
 }
 if($FullSlot) {
  $board="$out/board"
  & "$q/vlog.exe" -mfcu -sv "$board/rtl/regs_savestates.sv" imports.sv "$board/cart_nrom.sv" "$board/nes_rom_service.sv" "$repo/tests/nes-functional/fire165_pins1081.sv" "$repo/tests/nes-functional/fire165_pending1081.sv" "$repo/tests/nes-functional/fire1081_chapter.sv" *> "$out/reg-compile.log"
  if($LASTEXITCODE){throw 'reg compile'}
  Copy-Item -LiteralPath "$repo/../probes/nes-fire1081/chapter/chapter.chr" -Destination 'chapter.chr'
  foreach($test in 'fire165_pins1081','fire165_pending1081','fire1081_chapter'){
   & "$q/vsim.exe" -c $test '+trace=chapter.chr' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$test.log"
   if($LASTEXITCODE -or !(Select-String -LiteralPath "$out/$test.log" -SimpleMatch '# PASS ' -Quiet)){throw $test}
  }
  $py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
  foreach($test in '--bus','--full'){
   & $py -B "$repo/tools/replay_fire1082.py" "$env:USERPROFILE/Downloads/885f3408-a0000-1b-Fire Emble.nsv" --out $out --board $board $test
   if($LASTEXITCODE){throw "slot $test"}
  }
 }
} finally {Pop-Location}
