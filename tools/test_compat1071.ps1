# Pass this script's absolute path to the existing FLOAT wrapper.
param([ValidateSet('Cartridges','TitleBase','TitleCandidate')][string]$Suite='Cartridges')
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
    if($Suite -eq 'Cartridges') {
        & $py -B test_compat1071.py
    } else {
        $variant = if($Suite -eq 'TitleBase') {'base'} else {'rows'}
        & $py -B -c "from test_cart_resume1059 import run; run(1,sxrom=True,opening=True,tenchi='$variant')"
    }
    if($LASTEXITCODE) {throw "1071 $Suite failed"}
} finally {Pop-Location}
