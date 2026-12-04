$ErrorActionPreference='Stop'
$out=(Resolve-Path "$PSScriptRoot/../../probes/nes-cart1097").Path
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $py -B "$PSScriptRoot/test_exrom1097_window.py" *> "$out/window-test.log"
if($LASTEXITCODE){throw 'MMC5 CHR test failed'}
