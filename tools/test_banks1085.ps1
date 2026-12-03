$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-surom1085").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('banks1085-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    & "$q/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$q/vlog.exe" -sv "$out/board/nes_domain_reset124.sv" "$out/board/nes_source_epoch207.sv" "$root/rtl/nes_exrom_voyage1073.sv" "$root/tests/nes-functional/epoch1085_tb.sv" "$root/tests/nes-functional/exrom1085_tb.sv" *> "$out/banks-compile.log"
    if($LASTEXITCODE){throw '1085 compile failed'}
    & "$q/vsim.exe" -c epoch1085_tb -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/epoch.log"
    if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/epoch.log" -Pattern '^# PASS epoch')){throw 'epoch test failed'}
    foreach($name in 'knight2','knight3','danpei2'){
        Copy-Item "$out/$name.trace" trace.txt -Force
        & "$q/vsim.exe" -c exrom1085_tb '+trace=trace.txt' -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$name-rtl.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$name-rtl.log" -Pattern '^# PASS MMC5')){throw "$name bank test failed"}
    }
}finally{Pop-Location}
