$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$dest=Join-Path $PSScriptRoot '../../probes/nes-window1363'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
& $python -B "$PSScriptRoot/test_boards1363.py" *> "$dest/sweep.log"
if ($LASTEXITCODE) {throw 'BEGIN test failed'}
