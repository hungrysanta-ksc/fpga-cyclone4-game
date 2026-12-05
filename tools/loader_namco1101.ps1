# Run via the same FLOAT wrapper as the gameplay test.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-cart1101").Path
$src="$out/n163"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('namco1101-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    $tb=Get-Content -Raw "$root/tests/nes-functional/namco1099_loader.sv"
    $tb=$tb.Replace('b[6]=crc;', 'b[6]=crc ^ bad_crc;').Replace('byte rx[8];','byte rx[8]; bit bad_crc=0;')
    $tb=$tb.Replace('prg=half?',@'
   restart();bad_crc=1;packet('h60,0,2+4*half);bad_crc=0;
   if(!spi_failed || loaded || running)$fatal(1,"corrupt CRC accepted");
   $display("PASS damaged CRC half=%d",half);
   prg=half?
'@)
    Set-Content -Path loader.sv -Value $tb -Encoding ascii
    & "$bin/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$bin/vlog.exe" -sv "$src/nes_rom_loader.sv" "$src/nes_rom_physical.sv" "$src/nes_rom_boot.sv" "$src/nes_rom_spi.sv" loader.sv *> "$out/loader-compile.log"
    if($LASTEXITCODE){throw 'loader compile'}
    & "$bin/vsim.exe" -c namco1099_loader -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/loader.log"
    if($LASTEXITCODE -or @(Select-String -Path "$out/loader.log" -Pattern '^# PASS ').Count -ne 4){throw 'loader regression'}
}finally{Pop-Location}
