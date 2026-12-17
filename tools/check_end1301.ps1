# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=Join-Path $env:TEMP ('batch1301-'+[guid]::NewGuid().ToString('N'))
$probes=(Resolve-Path "$PSScriptRoot/../../probes").Path
$folder=Join-Path $probes 'nes-window1301'
$board=Join-Path $probes 'nes-window1300/fit01/inputs'
New-Item -ItemType Directory -Path $work | Out-Null
$files='nes_domain_reset124.sv','nes_native_mailbox206.sv','nes_e9_scan914.sv','nes_plan_batch206.sv'
foreach($name in $files){Copy-Item -LiteralPath (Join-Path $board $name) -Destination $work}
Copy-Item -LiteralPath "$PSScriptRoot/end1301_tb.sv" -Destination $work
foreach($name in 'old.hex','fixed.hex'){Copy-Item -LiteralPath (Join-Path $folder $name) -Destination $work}
Push-Location $work
try {
    & "$q/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$q/vlog.exe" -sv @files end1301_tb.sv *> compile.log
    Copy-Item compile.log -Destination $folder
    if($LASTEXITCODE){throw 'vlog failed'}
    & "$q/vsim.exe" -c -do 'onerror {quit -code 1}; run -all; quit -f' end1301_tb *> sim.log
    Select-String -Path sim.log -Pattern 'E9 |Fatal:|Error:|end1301_tb.sv\(' | ForEach-Object {$_.Line} | Set-Content (Join-Path $folder 'bench.txt')
    if($LASTEXITCODE -or !(Select-String -Quiet -Path sim.log -Pattern 'PASS E9')){throw 'E9 test failed'}
} finally {Pop-Location}
