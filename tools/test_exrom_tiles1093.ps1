$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$prior=(Resolve-Path "$root/../probes/nes-exrom1086").Path
$src=(Resolve-Path "$root/../probes/nes-cart1092/ex5").Path
$out=(Resolve-Path "$root/../probes/nes-cart1093").Path
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('tiles1093-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$bin/vlog.exe" -sv "$src/nes_domain_reset124.sv" "$src/nes_native_mailbox206.sv" "$src/nes_native_arbiter165.sv" "$out/nes_e9_scan914.sv" "$out/nes_plan_batch206.sv" "$out/nes_tile205.sv" "$out/nes_source_tile192.sv" "$root/tests/nes-functional/exrom1093_tb.sv" *> "$out/tiles-compile.log"
    if($LASTEXITCODE){throw 'compile failed'}
    foreach($name in 'knight2','knight3','danpei2'){
        Copy-Item "$out/$name.tiles" tiles.txt -Force
        Copy-Item "$prior/$name.hex" chr.hex -Force
        foreach($phase in 1,2){
            $log="$out/$name-checked$phase.log"
            & "$bin/vsim.exe" -c exrom1093_tb "+phase$phase" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
            if($LASTEXITCODE -or !(Select-String -Quiet -Path $log -Pattern '^# PASS large')){throw "$name phase $phase tiles failed"}
        }
    }
}finally{Pop-Location}
