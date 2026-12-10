$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if ($args[0] -eq 'final') {
    & $python -B "$PSScriptRoot/demand_cart1157.py" $args[1]
    if ($LASTEXITCODE) {throw 'Saturated reader failed'}
    & $python -B "$PSScriptRoot/edge_cart1157.py"
    if ($LASTEXITCODE) {throw 'ExRAM edge failed'}
    & $python -B "$PSScriptRoot/test_cart1157.py" boot loader registers epoch admit spi
} elseif ($args[0] -eq 'demand') {
    & $python -B "$PSScriptRoot/demand_cart1157.py" @($args | Select-Object -Skip 1)
} elseif ($args[0] -in @('edge')) {
    & $python -B "$PSScriptRoot/$($args[0])_cart1157.py"
} else {
    & $python -B "$PSScriptRoot/test_cart1157.py" @args
}
if ($LASTEXITCODE) {throw 'MMC5 gameplay, loader or display test failed'}
