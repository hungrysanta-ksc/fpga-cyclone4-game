param([Parameter(Mandatory=$true)][string]$Trial)
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$folder=Join-Path $root "probes/nes-window1371/$Trial"
$work=Join-Path $env:TEMP "nes-window1371-$Trial"
$bin='C:/altera_standard/25.1std/questa_fse/win64'
if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port | Where-Object {$_ -in 18000,18001,18002}) { throw 'Port busy' }
New-Item -ItemType Directory $folder,$work|Out-Null
foreach ($part in 'nes_run_observer134','nes_domain_reset124','nes_sink_spi165','nes_plan_spi200','nes_native_spi165','nes_geometry_sender653','nes_input_times1035'){
 Copy-Item -LiteralPath "$root/probes/nes-window1370/trial03/mx195u/$part.sv" -Destination $work
}
Copy-Item -LiteralPath "$PSScriptRoot/../tests/nes-functional/spi1277_tb.sv" -Destination $work
$job=Join-Path $folder 'simulate.ps1'
@"
Set-Location -LiteralPath '$work'
& '$bin/vlib.exe' work
if (`$LASTEXITCODE) {exit 1}
& '$bin/vlog.exe' -sv *.sv *> compile.log
if (`$LASTEXITCODE) {exit 1}
& '$bin/vsim.exe' -c -do 'onerror {quit -code 1};run -all;quit -f' work.spi1277_tb *> sim.log
exit `$LASTEXITCODE
"@ | Set-Content $job -Encoding utf8
try {
 & "$root/probes/questa-license/probe_float.ps1" -RunOnly -AfterSmokeScript (Resolve-Path -LiteralPath $job).Path -QuestaBin $bin *> $null
} finally {
 foreach($log in 'compile.log','sim.log'){
  if(Test-Path "$work/$log"){Copy-Item -LiteralPath "$work/$log" -Destination $folder}
 }
}
if (@(Select-String -Path "$folder/sim.log" -Pattern '^# PASS phase=').Count -ne 16) {throw 'Missing phase result'}
