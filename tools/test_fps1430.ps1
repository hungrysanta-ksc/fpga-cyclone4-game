$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1430"
$log=Join-Path $folder 'status.log'
$cases=@()
if ($env:NES1430_CASES) {
    $cases = $env:NES1430_CASES.Split(',')
    if ($env:NES1430_CASES -eq 'epoch') { $log=Join-Path $folder 'epoch.log' }
}
& $python -Bu "$PSScriptRoot/test_fps1430.py" @cases *> $log
if ($LASTEXITCODE) {throw 'MN4 check failed'}
