param([string[]]$Keys=@('mn4','m36'),[int]$Workers=4,[string]$Source='debug',[string]$Target='debugFit')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../probes").Path
$out=Join-Path $root 'nes-window1481'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$env:TEMP=$env:TMP=$out
$jobs=$Keys
$fit="$PSScriptRoot/fit_ff3_display1037.ps1"
$jobs | ForEach-Object -ThrottleLimit $Workers -Parallel {
    $ErrorActionPreference='Stop'
    $k=$_
    $board="$using:out/$using:Source/$k"
    $dest="$using:out/$k"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    if(Test-Path "$dest/$using:Target"){throw "existing $k"}
    try {
        & $using:fit -Board $board -Report "$dest/$using:Target" -ExportPSRAM -ExportSRAM -KeepInputs *> "$dest/$using:Target-build.log"
        "completed $k $(Get-Date)" | Set-Content "$dest/$using:Target-status.txt"
    }catch{
        "failed $k $_" | Set-Content "$dest/$using:Target-status.txt"
    }
}
