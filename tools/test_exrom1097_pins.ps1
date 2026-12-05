# Run through the temporary FLOAT wrapper. Keep trace material local to probes.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$prior=(Resolve-Path "$root/../probes/nes-exrom1086").Path
$out=New-Item -ItemType Directory -Force "$root/../probes/nes-cart1097/pins"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1093-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    $src="$out/../ex5w"
    'import regs_savestates::*;' | Set-Content -Encoding ascii imports.sv
    & "$bin/vlog.exe" -mfcu -sv +define+OBSERVE1093 +define+BATTLE1097 "$src/rtl/regs_savestates.sv" imports.sv "$src/cart_nrom.sv" "$src/nes_exrom_voyage1073.sv" "$root/tests/nes-functional/exrom1086_tb.sv" *> "$out/compile.log"
    if($LASTEXITCODE){throw 'compile failed'}
    $failed=@()
    foreach($name in 'knight2','knight3','danpei2'){
        Copy-Item "$out/$name.trace" trace.txt -Force
        Copy-Item "$prior/$name.hex" chr.hex -Force
        & "$bin/vsim.exe" -c exrom1086_tb '+trace=trace.txt' '+rom' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name.log" -Pattern '^# PASS MMC5')){$failed+=$name}
        Copy-Item pins.txt "$out/$name.pins" -Force
    }
    if($failed){throw "$failed replay failed"}
}finally{Pop-Location}
