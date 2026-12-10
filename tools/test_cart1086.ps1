param([switch]$PinsOnly,[switch]$ResumeOnly)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-cart1086").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('cart1086-'+[guid]::NewGuid().ToString('N')))
$failed=@()
Push-Location $work.FullName
try {
    if(!$ResumeOnly){
        & "$q/vlib.exe" work
        if($LASTEXITCODE){throw 'vlib failed'}
        & "$q/vlog.exe" -sv "$root/rtl/nes_cart1086.sv" "$root/tests/nes-functional/cart1086_tb.sv" *> "$out/compile.log"
        if($LASTEXITCODE){throw '1086 compile failed'}
        foreach($m in 10,190){
            Copy-Item "$out/$m.trace" trace.txt -Force
            & "$q/vsim.exe" -c cart1086_tb "-gM=$m" -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$m-rtl.log"
            if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$m-rtl.log" -Pattern '^# PASS cartridge')){$failed+=$m}
        }
    }
    if(!$PinsOnly){
        & "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -B "$PSScriptRoot/test_cart_resume1059.py" 10 190 *> "$out/cpu.log"
        if($LASTEXITCODE){throw 'CPU save/restore failed'}
    }
    if($failed){throw "$failed pin tests failed"}
}finally{Pop-Location}
