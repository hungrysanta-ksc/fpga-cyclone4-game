# Use as the AfterSmokeScript of the local Questa Starter FLOAT wrapper.
param([string]$Slot=(Join-Path $env:USERPROFILE 'Downloads/885f3408-a0000-1a-Fire Emble.nsv'))
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-fire1082").Path
$board="$out/board"
$q='C:/altera_standard/25.1std/questa_fse/win64'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$scratch=[IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('sh2-pairs-'+[guid]::NewGuid().ToString('N'))))
Push-Location $scratch.FullName
try {
    & "$q/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib'}
    & "$q/vlog.exe" -sv "$board/nes_tile205.sv" "$board/nes_native_arbiter165.sv" "$board/nes_source_tile192.sv" "$repo/tests/nes-functional/fire1082_planes.sv" *> "$out/pair-compile.log"
    if($LASTEXITCODE){throw 'pair compile'}
    & "$q/vsim.exe" -c fire1082_planes -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/pair-test.log"
    if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/pair-test.log" -SimpleMatch 'PASS 1089')){throw 'pair test'}
    & "$q/vlog.exe" -sv "$board/nes_rom_spi.sv" "$repo/tests/nes-functional/ff3_slot_stop1046_tb.sv" *> "$out/loader-compile.log"
    if($LASTEXITCODE){throw 'loader compile'}
    foreach($case in 'normal','fire_full_length'){
        & "$q/vsim.exe" -c ff3_slot_stop1046_tb "+$case" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/loader-$case.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/loader-$case.log" -SimpleMatch '# PASS ')){throw "STOP: $case"}
    }
    foreach($test in '--bus','--full'){
        & $py -B "$repo/tools/replay_fire1082.py" $Slot --board $board $test
        if($LASTEXITCODE){throw "failed: $test"}
    }
} finally {Pop-Location}
