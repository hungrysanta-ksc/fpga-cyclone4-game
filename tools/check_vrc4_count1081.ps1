# Run under the shared Questa Starter FLOAT wrapper.
param([string]$BoardName='board-21-final2')
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-fire1081").Path
$board=Join-Path $out $BoardName
$work=[IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('m21-count-'+[guid]::NewGuid().ToString('N')))).FullName
$bin='C:/altera_standard/25.1std/questa_fse/win64'
Push-Location $work
try {
 & "$bin/vlib.exe" work
 if($LASTEXITCODE){throw 'create library'}
 & "$bin/vlog.exe" -sv '+define+TEST_MIXED_PINS' "$board/nes_rom_loader.sv" "$board/nes_rom_physical.sv" "$board/nes_rom_boot.sv" "$board/nes_rom_spi.sv" "$repo/tests/nes-functional/vrc4_stop_count1081.sv" "$repo/tests/nes-functional/ff3_load_count_tb.sv" *> "$out/m21-count-compile.log"
 if($LASTEXITCODE){throw 'compile count tests'}
 foreach($top in 'vrc4_stop_count1081','ff3_load_count_tb'){
  $argsList=if($top -eq 'ff3_load_count_tb'){@('-gBYTES=393216','-gPRG_BYTES=262144')}else{@()}
  $log=Join-Path $out "$top-m21-count.log"
  & "$bin/vsim.exe" -c @argsList $top -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
  if($LASTEXITCODE -or !(Select-String -SimpleMatch '# PASS' -Path $log)){throw "$top failed"}
 }
} finally {Pop-Location}
