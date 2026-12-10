$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-cart1094").Path
$src=(Resolve-Path "$root/../probes/nes-cart1092/ex5").Path
$prev=(Resolve-Path "$root/../probes/nes-cart1093").Path
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1094-'+[guid]::NewGuid().ToString('N')))
function Run-Test($top,$label,$phase=1) {
    $log="$out/$label.log"
    & "$bin/vsim.exe" -c $top "+phase$phase" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
    if($LASTEXITCODE -or !(Select-String -Quiet -Path $log -Pattern '^# PASS ')){throw "$label failed"}
}
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    if($env:EXROM1094_READER -eq 'spi'){
        & "$bin/vlog.exe" -sv "$src/nes_input_times1035.sv" "$src/nes_geometry_sender653.sv" "$src/nes_native_spi165.sv" "$out/native_spi165_tb.sv" *> "$out/spi-compile.log"
        if($LASTEXITCODE){throw 'spi compile'}
        foreach($name in 'knight2','knight3','danpei2'){
            Copy-Item "$out/$name.records" records.hex -Force
            $n=(Get-Content records.hex).Count
            & "$bin/vsim.exe" -c native_spi165_tb "+COUNT=$n" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name-spi.log"
            if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name-spi.log" -Pattern '^# PASS SPI165')){throw "$name spi failed"}
            Copy-Item transactions.txt "$out/$name.spi" -Force
        }
        return
    }
    if($env:EXROM1094_READER -eq '1'){
        & "$bin/vlog.exe" -sv "$src/nes_domain_reset124.sv" "$src/nes_native_mailbox206.sv" "$src/nes_native_arbiter165.sv" "$prev/nes_e9_scan914.sv" "$prev/nes_plan_batch206.sv" "$prev/nes_tile205.sv" "$prev/nes_source_tile192.sv" "$out/reader.sv" *> "$out/reader-compile.log"
        if($LASTEXITCODE){throw 'reader compile'}
        foreach($name in 'knight2','knight3','danpei2'){
            Copy-Item "$out/$name.plans" tiles.txt -Force
            Copy-Item "$root/../probes/nes-exrom1086/$name.hex" chr.hex -Force
            foreach($phase in 1,2){Run-Test exrom1094_reader_tb "$name-reader$phase" $phase}
        }
        return
    }
    foreach($f in (Get-ChildItem "$out/common*.sv")){
        & "$bin/vlog.exe" -sv $f.FullName "$root/tests/nes-functional/cart_wait1094_tb.sv" *> "$out/$($f.BaseName)-compile.log"
        if($LASTEXITCODE){throw 'common compile'}
        Run-Test cart_wait1094_tb $f.BaseName
    }
    & "$bin/vlog.exe" -sv "$out/nes_native_planes165.sv" "$out/nes_native_compact181.sv" "$out/nes_native_frame201.sv" "$out/nes_native_export203.sv" "$root/tests/nes-functional/exrom1094_capture_tb.sv" *> "$out/capture-compile.log"
    if($LASTEXITCODE){throw 'capture compile'}
    foreach($name in 'knight2','knight3','danpei2'){
        Copy-Item "$prev/$name.tiles" tiles.txt -Force
        Run-Test exrom1094_capture_tb "$name-capture"
        Copy-Item capture.txt "$out/$name.records" -Force
    }
}finally{Pop-Location}
