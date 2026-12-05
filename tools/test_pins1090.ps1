$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path (Split-Path $root -Parent) 'probes/nes-cart1090'
$q='C:/altera_standard/25.1std/questa_fse/win64'
$job=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('sx16-'+[guid]::NewGuid().ToString('N')))
Push-Location $job.FullName
try {
 & "$q/vlib.exe" work
 if($LASTEXITCODE){throw 'vlib failed'}
 Get-Content "$out/../nes-surom1085/ff2.trace"|Where-Object {$_ -match '^[0134] '}|Set-Content -Encoding ascii trace.txt
 & "$q/vlog.exe" -sv "$out/board/cart_nrom.sv" "$out/board/nes_rom_loader.sv" "$root/tests/nes-functional/sx16_pins1090_tb.sv" "$root/tests/nes-functional/ff3_load_count_tb.sv" *> "$out/pins-compile.log"
 if($LASTEXITCODE){throw 'pin compile failed'}
 foreach($tb in 'sx16_pins1090_tb','ff3_load_count_tb'){
  $opt=if($tb -eq 'ff3_load_count_tb'){'-gBYTES=524288'}
  & "$q/vsim.exe" -c $tb $opt -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$tb.log"
  if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$tb.log" -Pattern '^# PASS ')){throw "$tb failed"}
 }
}finally{Pop-Location}
