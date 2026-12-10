$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-cart1096").Path
$src="$out/ex5w"
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_exrom1096_irq.py" *> "$out/irq-test.log"
if($LASTEXITCODE){throw 'IRQ capture'}
if($env:IRQ_ONLY1096 -eq '1'){return}
$cap="$repo/../probes/nes-cart1094"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1096-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
 & "$bin/vlib.exe" work
 if($LASTEXITCODE){throw 'library'}
 & "$bin/vlog.exe" -sv "$src/nes_rom_loader.sv" "$src/nes_rom_physical.sv" "$src/nes_rom_boot.sv" "$src/nes_rom_spi.sv" "$repo/tests/nes-functional/exrom1096_loader.sv" "$src/nes_input_times1035.sv" "$src/nes_native_spi165.sv" "$cap/native_spi165_tb.sv" *> "$out/compile.log"
 if($LASTEXITCODE){throw 'compile'}
 & "$bin/vsim.exe" -c exrom1096_loader -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/loader.log"
 if($LASTEXITCODE -or @(Select-String -Path "$out/loader.log" -Pattern '^# PASS ExROM').Count -ne 2){throw 'loader'}
 foreach($name in 'knight2','knight3','danpei2'){
    Copy-Item "$cap/$name.records" records.hex -Force
    $n=(Get-Content records.hex).Count
    & "$bin/vsim.exe" -c native_spi165_tb "+COUNT=$n" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name-spi.log"
    if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name-spi.log" -Pattern '^# PASS SPI165')){throw "$name spi failed"}
    Copy-Item transactions.txt "$out/$name.spi" -Force
    if((Get-FileHash "$out/$name.spi").Hash -ne (Get-FileHash "$cap/$name.spi").Hash){throw "$name stream"}
 }
} finally {Pop-Location}
