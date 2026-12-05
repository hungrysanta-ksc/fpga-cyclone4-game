# Re-time the very same routed netlist with the pre-guidance SDC.
param([Parameter(Mandatory)][string]$Job,[Parameter(Mandatory)][string]$Report)
$ErrorActionPreference='Stop'
$src=(Resolve-Path -LiteralPath $Job).Path
$out=(Resolve-Path -LiteralPath $Report).Path
if ((Get-FileHash "$src/board.rbf").Hash -ne (Get-FileHash "$out/board.rbf").Hash) {throw 'Wrong route'}
$work=Join-Path $env:TEMP ('ux-signoff-'+[guid]::NewGuid().ToString('N'))
Copy-Item -LiteralPath $src -Destination $work -Recurse
Push-Location $work
try {
 $sdc=Get-Content -LiteralPath board.sdc
 $guide='set_max_delay 5.1 -from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|fault}] -to [cdc181_exact {nes_screen_status151:screen_status|drive_sync[0]}]'
 if ($sdc[-1] -cne $guide) {throw 'Unexpected fitter guidance'}
 $sdc[0..($sdc.Count-2)]|Set-Content board.sdc -Encoding ascii
 $nominal=Get-Content -Raw -LiteralPath "$out/../fit-unh/inputs/board.sdc"
 if ((Get-Content -Raw board.sdc).TrimEnd().Replace([string][char]13,"") -cne $nominal.TrimEnd().Replace([string][char]13,"")) {throw 'Baseline SDC changed'}
 & 'C:/altera_lite/25.1std/quartus/bin64/quartus_sta.exe' board *> "$out/nominal.log"
 if($LASTEXITCODE){throw 'STA failed'}
 $result=New-Item -Type Directory -Path "$out/nominal"
 Copy-Item board.sdc,output_files/board.sta.rpt,output_files/board.sta.summary,output_files/board.fit.summary,output_files/board.fit.rpt,board.rbf -Destination $result
 Copy-Item "$out/io.tsv","$out/sram.tsv" -Destination $result
}finally{Pop-Location}
