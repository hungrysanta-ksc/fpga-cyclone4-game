$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1431"
$cases=@()
if ($env:NES1431_CASES) { $cases=$env:NES1431_CASES.Split(',') }
$log=Join-Path $folder ('test-'+[guid]::NewGuid().ToString('N')+'.log')
$env:PYTHONPATH=(Resolve-Path "$PSScriptRoot/../../.tools/arm259-python").Path
& $python -Bu "$PSScriptRoot/test_fps1431.py" @cases *> $log
if ($LASTEXITCODE) {throw "M5U test failed, see $log"}
