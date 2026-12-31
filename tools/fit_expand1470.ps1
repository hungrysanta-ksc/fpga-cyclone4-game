param([int]$Workers=4)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../probes").Path
$out=Join-Path $root 'nes-window1470'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$env:TEMP=$env:TMP=$out
$jobs=(Get-Content "$root/nes-window1468/review.json" -Raw|ConvertFrom-Json -AsHashtable).GetEnumerator() |
    Where-Object {$_.Value.source -eq 'full' -and $_.Key -notin 'mxr','v26'} |
    Sort-Object {$_.Value.prior.LAB}
if($jobs.Count -ne 22){throw 'unexpected cohort'}
$fit="$PSScriptRoot/fit_ff3_display1037.ps1"
$jobs | ForEach-Object -ThrottleLimit $Workers -Parallel {
    $ErrorActionPreference='Stop'
    $k=$_.Key
    $board="$using:root/nes-window1468/$k/board"
    $dest="$using:out/$k"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    if(Test-Path "$dest/fit"){throw "existing $k"}
    try {
        & $using:fit -Board $board -Report "$dest/fit" -ExportPSRAM -ExportSRAM -KeepInputs *> "$dest/build.log"
        "completed $k $(Get-Date)" | Set-Content "$dest/status.txt"
    }catch{
        "failed $k $_" | Set-Content "$dest/status.txt"
    }
}
