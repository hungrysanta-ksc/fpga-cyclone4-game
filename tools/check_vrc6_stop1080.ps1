# Run inside the project's Questa FLOAT wrapper.
param([ValidateSet('vrc6','vrc4')][string]$Profile='vrc6')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/..").Path
$probes = (Resolve-Path "$root/../probes").Path
$tb = "$root/tests/nes-functional/ff3_slot_stop1046_tb.sv"
$bin = 'C:/altera_standard/25.1std/questa_fse/win64'
$versions = @(1079,1080)
$sources = @("$probes/nes-vrc61079/board", "$probes/nes-vrc61080/board")
$outputRoot = "$probes/nes-vrc61080/loader-test"
if ($Profile -eq 'vrc4') {
    $versions = @(1059,1081)
    $sources = @("$probes/nes-carts1059/board-21", "$probes/nes-fire1081/board-21")
    $outputRoot = "$probes/nes-fire1081/test-21"
}
$out = [IO.Directory]::CreateDirectory($outputRoot).FullName
$scratch = [IO.Directory]::CreateDirectory((Join-Path $env:TEMP ('vrc6-stop1080-'+[guid]::NewGuid().ToString('N')))).FullName
Push-Location $scratch
try {
    for ($i=0; $i -lt $versions.Count; $i++) {
        $lib = "${Profile}_$($versions[$i])"
        if (!(Test-Path -LiteralPath $lib)) {
            & "$bin/vlib.exe" $lib
            if ($LASTEXITCODE) {throw 'vlib'}
        }
        & "$bin/vlog.exe" -work $lib -sv "$($sources[$i])/nes_rom_spi.sv" $tb *> "$out/$lib-compile.log"
        if ($LASTEXITCODE) {throw "$lib compile"}
        $cases = if ($i -eq 0) {"${Profile}_control"} else {'normal', "${Profile}_full_length"}
        foreach ($caseName in $cases) {
            $log = "$out/$lib-$caseName.log"
            & "$bin/vsim.exe" -c "$lib.ff3_slot_stop1046_tb" "+$caseName" -do 'onerror {quit -code 1}; run -all; quit -f' *> $log
            if ($LASTEXITCODE -or !(Select-String -LiteralPath $log -SimpleMatch '# PASS ')) {throw "$lib $caseName"}
        }
    }
} finally {
    Pop-Location
}
