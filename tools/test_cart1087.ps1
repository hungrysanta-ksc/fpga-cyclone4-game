param([switch]$LoaderOnly,[switch]$SlotOnly)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-cart1087").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('cart1087-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    if(!$SlotOnly){
        foreach($v in 1086,1087){
            foreach($m in 10,190){
                $lib="cart${v}_$m"
                & "$q/vlib.exe" $lib
                if($LASTEXITCODE){throw 'vlib failed'}
                & "$q/vlog.exe" -work $lib -sv "$root/../probes/nes-cart$v/board-$m/nes_rom_spi.sv" "$root/tests/nes-functional/ff3_slot_stop1046_tb.sv" *> "$out/$lib-compile.log"
                if($LASTEXITCODE){throw "$lib compile failed"}
                $cases=@("cart$v")
                if($v -eq 1087){$cases+='normal'}
                foreach($case in $cases){
                    $log="$out/$lib-$case.log"
                    & "$q/vsim.exe" -c "$lib.ff3_slot_stop1046_tb" "+$case" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
                    if($LASTEXITCODE -or !(Select-String -Quiet -Path $log -Pattern '^# PASS ')){throw "$lib $case failed"}
                }
                if($v -eq 1087){
                    $b="$out/board-$m"
                    $id=if($m -eq 10){126}else{127}
                    & "$q/vlog.exe" -work $lib -sv '+define+TEST_MIXED_PINS' "$b/nes_rom_loader.sv" "$b/nes_rom_physical.sv" "$b/nes_rom_boot.sv" "$b/nes_rom_spi.sv" "$root/tests/nes-functional/vrc4_stop_count1081.sv" *> "$out/$lib-pins-compile.log"
                    if($LASTEXITCODE){throw "$lib count compile"}
                    $log="$out/$lib-pins.log"
                    & "$q/vsim.exe" -c "$lib.vrc4_stop_count1081" "-gPROFILE=$id" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
                    if($LASTEXITCODE -or !(Select-String -Quiet -Path $log -Pattern '^# PASS ')){throw "$lib count"}
                }
            }
        }
    }
    if(!$LoaderOnly){
        & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B "$PSScriptRoot/replay_cart1087.py" *> "$out/cpu.log"
        if($LASTEXITCODE){throw 'CPU restore failed'}
    }
}finally{Pop-Location}
