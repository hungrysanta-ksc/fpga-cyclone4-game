$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$root/../probes/nes-surom1085").Path
$q='C:/altera_standard/25.1std/questa_fse/win64'
$work=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('surom1085-'+[guid]::NewGuid().ToString('N')))
Push-Location $work.FullName
try {
    Copy-Item "$out/ff1.trace" ff1.trace
    & "$q/vlib.exe" work
    if($LASTEXITCODE){throw 'vlib failed'}
    & "$q/vlog.exe" -sv '+define+TEST_MIXED_PINS' "$out/board/cart_nrom.sv" "$out/board/nes_rom_loader.sv" "$root/tests/nes-functional/surom1085_tb.sv" "$root/tests/nes-functional/ff3_load_count_tb.sv" *> "$out/pins-compile.log"
    if($LASTEXITCODE){throw 'pin compile failed'}
    foreach($test in 'surom1085_tb','ff3_load_count_tb'){
        & "$q/vsim.exe" -c $test -do 'onerror {quit -code 1}; run -all; quit -f' *> "$out/$test.log"
        if($LASTEXITCODE -or !(Select-String -Quiet -Path "$out/$test.log" -Pattern '^# PASS ')){throw "$test failed"}
    }
}finally{Pop-Location}
Push-Location $PSScriptRoot
try {
    $python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
    & $python -B -c "from test_cart_resume1059 import run;run(1,cpu_board='surom')"
    if($LASTEXITCODE){throw 'CPU save/restore failed'}
}finally{Pop-Location}
