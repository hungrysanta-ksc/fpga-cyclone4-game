$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if ($args[0] -in @('edge','bus')) {
    & $python -B "$PSScriptRoot/$($args[0])_cart1156.py"
} else {
    & $python -B "$PSScriptRoot/test_cart1156.py" @args
}
if ($LASTEXITCODE) {throw 'MMC5 gameplay, loader or display test failed'}
