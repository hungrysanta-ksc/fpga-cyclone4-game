param([switch]$BusAndResumeOnly)
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$job=Join-Path $PSScriptRoot test_voyage1073.py
$failures=@()
if (!$BusAndResumeOnly) {
    & $python -B $job
    if ($LASTEXITCODE) { $failures+='mapper and opening' }
}
foreach ($test in @('--resume','--physical')) {
    & $python -B $job $test
    if ($LASTEXITCODE) { $failures+=$test }
}
if ($failures) { throw ("Voyage verification failed for " + ($failures -join ', ')) }
