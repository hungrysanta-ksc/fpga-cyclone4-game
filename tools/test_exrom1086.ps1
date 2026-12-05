$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-exrom1086").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('exrom1086-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$q/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$q/vlog.exe" -sv "$out/cart_nrom.sv" "$root/rtl/nes_exrom_voyage1073.sv" "$root/tests/nes-functional/exrom1086_tb.sv" *> "$out/compile.log"
    if($LASTEXITCODE){throw '1086 compile failed'}
    $failed=@()
    foreach($name in 'knight2','knight3','danpei2','jump2'){
        Copy-Item "$out/$name.trace" trace.txt -Force
        $mode='+rom'
        if($name -eq 'jump2'){$mode='+ram'}else{Copy-Item "$out/$name.hex" chr.hex -Force}
        & "$q/vsim.exe" -c exrom1086_tb '+trace=trace.txt' $mode -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name-rtl.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name-rtl.log" -Pattern '^# PASS MMC5')){$failed+=$name}
    }
    if($failed){throw "$failed pin tests failed"}
}finally{Pop-Location}
