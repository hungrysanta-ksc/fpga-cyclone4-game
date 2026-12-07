$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if ($args[0] -in 'scene','replay') {
    $job=$args[0]
    $targets=@($args | Select-Object -Skip 1)
    & $python -B "$PSScriptRoot/${job}_cart1160.py" @targets
} else {
    & $python -B "$PSScriptRoot/test_cart1160.py" @args
}
if ($LASTEXITCODE) {throw 'MMC5 replay failed'}
