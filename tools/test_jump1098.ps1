# Run through the temporary FLOAT wrapper. Keep trace material local to probes.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=New-Item -ItemType Directory -Force "$root/../probes/nes-cart1098"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1093-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    $src="$out/ex5r"
    'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
    & "$bin/vlog.exe" -mfcu -sv +define+JUMP1098 "+incdir+$root/tests/nes-functional" "$src/nes_chr_snapshot.sv" +define+BATTLE1097 "$src/rtl/regs_savestates.sv" imports.sv "$src/cart_nrom.sv" "$src/nes_exrom_voyage1073.sv" "$root/tests/nes-functional/exrom1086_tb.sv" *> "$out/compile.log"
    if($LASTEXITCODE){throw 'compile failed'}
    & "$bin/vcom.exe" -2008 "$src/rtl/bus_savestates.vhd" "$src/rtl/savestates.vhd" *> "$out/slot-compile.log"
    if($LASTEXITCODE){throw 'vcom'}
    & "$bin/vlog.exe" -sv "$src/nes_rom_loader.sv" "$src/nes_rom_physical.sv" "$src/nes_rom_boot.sv" "$src/nes_rom_spi.sv" "$root/tests/nes-functional/jump1098_loader.sv" "$root/tests/nes-functional/jump1098_slot.sv" *> "$out/loader-compile.log"
    if($LASTEXITCODE){throw 'loader compile'}
    $failed=@()
    foreach($job in 'loader','slot'){
        & "$bin/vsim.exe" -c "jump1098_$job" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$job.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$job.log" -Pattern '^# PASS ')){$failed+=$job}
    }
    foreach($name in 'jump2','late1800','late3600'){
        Copy-Item "$out/$name.trace" trace.txt -Force
        $phase=if($name -eq 'jump2'){'+opening'}else{'+late'}
        & "$bin/vsim.exe" -c exrom1086_tb '+trace=trace.txt' $phase -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name.log" -Pattern '^# PASS MMC5')){$failed+=$name}
    }
    if($failed){throw "$failed replay failed"}
}finally{Pop-Location}
