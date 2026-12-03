# Run through the temporary FLOAT wrapper. Keep trace material local to probes.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$prior=(Resolve-Path "$root/../probes/nes-exrom1086").Path
$out=New-Item -ItemType Directory -Force "$root/../probes/nes-cart1093"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1093-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$bin/vlog.exe" -sv +define+OBSERVE1093 "$prior/cart_nrom.sv" "$root/rtl/nes_exrom_voyage1073.sv" "$root/tests/nes-functional/exrom1086_tb.sv" *> "$out/compile.log"
    if($LASTEXITCODE){throw 'compile failed'}
    foreach($name in 'knight2','knight3','danpei2'){
        Copy-Item "$prior/$name.trace" trace.txt -Force
        Copy-Item "$prior/$name.hex" chr.hex -Force
        & "$bin/vsim.exe" -c exrom1086_tb '+trace=trace.txt' '+rom' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name.log" -Pattern '^# PASS MMC5')){throw "$name replay failed"}
        Copy-Item pins.txt "$out/$name.pins" -Force
    }
}finally{Pop-Location}
