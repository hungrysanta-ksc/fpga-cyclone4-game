# SPDX-License-Identifier: MIT
param([string]$Trial="spi02")
$ErrorActionPreference='Stop'
$bin="C:/altera_standard/25.1std/questa_fse/win64"
$probes=(Resolve-Path "$PSScriptRoot/../../probes").Path
if(Test-Path 'Q:/'){throw "Q: occupied"}
& subst Q: (Split-Path $probes)
if($LASTEXITCODE){throw "ASCII root"}
try {
$probes='Q:/probes'
foreach($k in 'mn4','m36'){
    foreach($v in '1480','1481'){
        $dir="$probes/nes-window1481/$Trial/$v-$k"
        New-Item -ItemType Directory -Path $dir | Out-Null
        Push-Location $dir
        try {
            $src="$probes/nes-window$v/debug/$k"
            $opts=@()
            if($v -eq '1480'){$opts+='+define+BROKEN'}
            if($k -eq 'mn4'){$opts+='+define+MN4'}
            & "$bin/vlib.exe" work *> vlib.log
            if($LASTEXITCODE){throw 'vlib'}
            & "$bin/vlog.exe" -sv @opts "$src/nes_menu_reply.sv" "$src/nes_display1010.sv" "$src/nes_screen_status151.sv" "Q:/repository-nes-milestone/tools/status_fps1481.sv" *> vlog.log
            if($LASTEXITCODE){throw 'compile'}
            & "$bin/vsim.exe" -c work.status_fps1481 -do 'onerror {quit -code 1}; run -all; quit -f' *> simulation.log
            if($LASTEXITCODE -or !(Select-String -Path simulation.log -SimpleMatch 'PASS STATUS MENU DMA RESET' -Quiet)){throw 'SPI test'}
        } finally {Pop-Location}
    }
}
} finally {& subst Q: /D}
