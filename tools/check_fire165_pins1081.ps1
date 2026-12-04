# Run with the project's Starter FLOAT wrapper.
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-fire1081").Path
$board="$out/board"
$q='C:/altera_standard/25.1std/questa_fse/win64'
$scratch=[IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('fire-pins-'+[guid]::NewGuid().ToString('N'))))
Push-Location $scratch.FullName
try {
    & "$q/vlib.exe" work
    if ($LASTEXITCODE) { throw 'vlib' }
    Set-Content -Encoding ascii -LiteralPath imports.sv -Value 'import regs_savestates::*;'
    & "$q/vlog.exe" -mfcu -sv "$board/rtl/regs_savestates.sv" imports.sv "$board/cart_nrom.sv" "$board/nes_rom_service.sv" "$repo/tests/nes-functional/fire165_pins1081.sv" "$repo/tests/nes-functional/fire165_pending1081.sv" "$repo/tests/nes-functional/fire1081_chapter.sv" *> "$out/pins-compile.log"
    if ($LASTEXITCODE) { throw 'cart pin compilation' }
    & "$q/vsim.exe" -c fire165_pins1081 -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/pins-test.log"
    if ($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/pins-test.log" -SimpleMatch '# PASS mapper165 pins')) { throw 'cart pin comparison' }
    & "$q/vsim.exe" -c fire165_pending1081 -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/pending-test.log"
    if ($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/pending-test.log" -SimpleMatch '# PASS mapper165 outstanding')) { throw 'mapper outstanding ROM request' }
    Copy-Item -LiteralPath "$out/chapter/chapter.chr" -Destination chapter.chr
    & "$q/vsim.exe" -c fire1081_chapter '+trace=chapter.chr' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/chapter-pins.log"
    if ($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/chapter-pins.log" -SimpleMatch '# PASS Chapter 1 CHR pins')) { throw 'Chapter 1 mapper pin replay' }
    & "$q/vlog.exe" -sv "$board/nes_rom_spi.sv" "$repo/tests/nes-functional/ff3_slot_stop1046_tb.sv" *> "$out/loader-compile.log"
    if ($LASTEXITCODE) { throw 'loader compilation' }
    foreach ($case in 'normal','fire_full_length') {
        & "$q/vsim.exe" -c ff3_slot_stop1046_tb "+$case" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/loader-$case.log"
        if ($LASTEXITCODE -or !(Select-String -Quiet -LiteralPath "$out/loader-$case.log" -SimpleMatch '# PASS ')) { throw "loader $case" }
    }
} finally {
    Pop-Location
}
