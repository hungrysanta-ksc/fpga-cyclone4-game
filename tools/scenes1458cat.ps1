# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$folder="$PSScriptRoot/../../probes/nes-window1458/scenes"
$log=if ($args -contains '--nmi') {'catnmi-rtl.log'} elseif ($args -contains '--follow') {'catrun-rtl.log'} else {'catfield-rtl.log'}
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Push-Location "$PSScriptRoot/.."
try {
    & $python -Bu -X utf8 "$PSScriptRoot/scenes1458cat.py" --rtl @args *> "$folder/$log"
    if ($LASTEXITCODE) {throw 'MN4 NMI failed'}
} finally {Pop-Location}
