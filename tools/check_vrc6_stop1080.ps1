# Run inside the project's Questa FLOAT wrapper.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/..").Path
$probes = (Resolve-Path "$root/../probes").Path
$tb = "$root/tests/nes-functional/ff3_slot_stop1046_tb.sv"
$bin = 'C:/altera_standard/25.1std/questa_fse/win64'
$out = [IO.Directory]::CreateDirectory("$probes/nes-vrc61080/loader-test").FullName
$scratch = [IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('vrc6-stop1080-'+[guid]::NewGuid().ToString('N')))).FullName
Push-Location $scratch
try {
    foreach ($version in 1079,1080) {
        $lib = "vrc6_$version"
        if (!(Test-Path -LiteralPath $lib)) {
            & "$bin/vlib.exe" $lib
            if ($LASTEXITCODE) {throw 'vlib'}
        }
        & "$bin/vlog.exe" -work $lib -sv "$probes/nes-vrc6$version/board/nes_rom_spi.sv" $tb *> "$out/$lib-compile.log"
        if ($LASTEXITCODE) {throw "$lib compile"}
        $cases = if ($version -eq 1079) {'vrc6_control'} else {'normal', 'vrc6_full_length'}
        foreach ($caseName in $cases) {
            $log = "$out/$lib-$caseName.log"
            & "$bin/vsim.exe" -c "$lib.ff3_slot_stop1046_tb" "+$caseName" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
            if ($LASTEXITCODE -or !(Select-String -LiteralPath $log -SimpleMatch '# PASS ')) {throw "$lib $caseName"}
        }
    }
} finally {
    Pop-Location
}
