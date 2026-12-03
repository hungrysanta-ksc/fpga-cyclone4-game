$ErrorActionPreference='Stop'
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/replay_cart1088.py" @args
if($LASTEXITCODE){throw "Cart slot SPI and PSRAM replay failed"}
