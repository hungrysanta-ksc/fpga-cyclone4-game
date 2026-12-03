# Run through the temporary FLOAT wrapper. Keep trace material local to probes.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=New-Item -ItemType Directory -Force "$root/../probes/nes-cart1099"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1093-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    $src="$out/n163"
    'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
    & "$bin/vlog.exe" -mfcu -sv "$src/rtl/regs_savestates.sv" imports.sv "$src/cart_nrom.sv" "$root/tests/nes-functional/namco1099_tb.sv" *> "$out/compile.log"
    if($LASTEXITCODE){throw 'compile failed'}
    & "$bin/vcom.exe" -2008 "$src/rtl/bus_savestates.vhd" "$src/rtl/savestates.vhd" *> "$out/slot-compile.log"
    if($LASTEXITCODE){throw 'vcom'}
    & "$bin/vlog.exe" -sv "$src/nes_rom_loader.sv" "$src/nes_rom_physical.sv" "$src/nes_rom_boot.sv" "$src/nes_rom_spi.sv" "$root/tests/nes-functional/namco1099_loader.sv" "$root/tests/nes-functional/namco1099_slot.sv" *> "$out/loader-compile.log"
    if($LASTEXITCODE){throw 'loader compile'}
    $failed=@()
    foreach($job in 'loader','slot'){
        & "$bin/vsim.exe" -c "namco1099_$job" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$job.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$job.log" -Pattern '^# PASS ')){$failed+=$job}
    }
    foreach($name in 'san','you'){
        Copy-Item "$out/$name.trace" trace.txt -Force
        $phase=if($name -eq 'san'){'+normal'}else{'+half'}
        & "$bin/vsim.exe" -c namco1099_tb '+trace=trace.txt' $phase -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name.log" -Pattern '^# PASS N163')){$failed+=$name}
    }
    if($failed){throw "$failed replay failed"}
}finally{Pop-Location}
