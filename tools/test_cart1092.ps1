param([switch]$Resume)
$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if($Resume){
    Push-Location $PSScriptRoot
    try {
        & $py -B -c "from test_cart_resume1059 import run; run(1,sxrom='bank1092')"
    }finally{Pop-Location}
}else{
    & $py -B "$PSScriptRoot/test_cart1092.py"
}
if($LASTEXITCODE){throw 'FF2 bank edge test failed'}
if(!$Resume){
    $root=(Resolve-Path "$PSScriptRoot/..").Path
    $out=(Resolve-Path "$root/../probes/nes-cart1092").Path
    $board="$out/sx16"
    $bin='C:/altera_standard/25.1std/questa_fse/win64'
    $tmp=New-Item -Type Directory -Path (Join-Path $env:TEMP ('menu1092-'+[guid]::NewGuid().ToString('N')))
    Push-Location $tmp.FullName
    try{
        & "$bin/vlib.exe" work
        if($LASTEXITCODE){throw 'work library'}
        & "$bin/vlog.exe" -sv "$board/nes_display1010.sv" "$board/nes_screen_status151.sv" "$board/nes_menu_reply.sv" "$root/tests/nes-functional/ff3_menu_link_tb.sv" *> "$out/menu-vlog.log"
        if($LASTEXITCODE){throw 'menu compile'}
        & "$bin/vsim.exe" -c ff3_menu_link_tb -do 'onerror {quit -code 1};run -all;quit -f' *> "$out/menu-vsim.log"
        if($LASTEXITCODE -or !(Select-String -LiteralPath "$out/menu-vsim.log" -SimpleMatch 'PASS FF3')){throw 'menu STOP'}
    }finally{Pop-Location}
}
