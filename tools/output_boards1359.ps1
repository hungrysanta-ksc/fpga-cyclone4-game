# Confirm the endpoint inventory with the actual bitstream and original constraints.
param([ValidateSet('ex5w','x5u')][string]$Profile='ex5w',[string]$Trial='trial01')
$ErrorActionPreference='Stop'
$work=(Resolve-Path "$PSScriptRoot/../../probes/nes-window1359").Path
$ref=if($Profile -eq 'ex5w'){"$work/../nes-cart1097/fit01"}else{"$work/$Trial/fit"}
$out=if($Profile -eq 'ex5w'){"$work/ref-ex5w"}else{"$work/probe"}
$prev=$env:TEMP
try {
    $env:TEMP=(New-Item -ItemType Directory -Path "$work/job-$Profile").FullName
    & "$PSScriptRoot/fit_ff3_display1037.ps1" -Board "$ref/inputs" -Report $out -ExportPSRAM -ExportSRAM
    if((Get-FileHash "$ref/board.rbf").Hash -ne (Get-FileHash "$out/board.rbf").Hash){throw 'RBF mismatch'}
    $job=Get-ChildItem "$env:TEMP/ff3-fit-*" -Directory
    if($job.Count -ne 1){throw 'job count'}
    Copy-Item "$PSScriptRoot/report_outputs1327.tcl" "$($job.FullName)/probe.tcl"
    Push-Location $job.FullName
    try {
        & C:/altera_lite/25.1std/quartus/bin64/quartus_sta.exe -t probe.tcl outputs1327.tsv *> "$out/output.log"
        if($LASTEXITCODE){throw 'probe failed'}
        Copy-Item outputs1327.tsv "$out/outputs1327.tsv"
    }finally{Pop-Location}
}finally{$env:TEMP=$prev}
