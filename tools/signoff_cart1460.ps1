param([Parameter(Mandatory)][string]$Job)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../probes/nes-window1460").Path
$jobPath=(Resolve-Path -LiteralPath $Job).Path
if((Split-Path $jobPath -Parent) -ne $root -or (Split-Path $jobPath -Leaf) -notlike 'ff3-fit-*'){throw 'Expected a local 1460 fit job'}
$out=(New-Item -ItemType Directory -Path "$root/signoff").FullName
function Assert-EqualFiles([string]$a,[string]$b){
 if((Get-FileHash -LiteralPath $a).Hash -ne (Get-FileHash -LiteralPath $b).Hash){throw "Input mismatch $a"}
}
Assert-EqualFiles "$jobPath/board.rbf" "$root/fit/board.rbf"
Assert-EqualFiles "$jobPath/output_files/board.sof" "$root/fit/board.sof"
foreach($f in Get-ChildItem "$root/fit/inputs" -Recurse -File){
 $name=$f.FullName.Substring("$root/fit/inputs/".Length)
 if($name -ne 'board.sdc'){Assert-EqualFiles $f.FullName "$root/sync/$name"}
 if($name -match '\.(sv|v|hex|qsf)$'){Assert-EqualFiles $f.FullName "$jobPath/$name"}
}
Copy-Item -LiteralPath "$root/sync" -Destination "$out/inputs" -Recurse
Copy-Item -LiteralPath "$root/fit/board.rbf","$root/fit/board.sof","$root/fit/board.fit.summary","$root/fit/board.fit.rpt" -Destination $out
$q='C:/altera_lite/25.1std/quartus/bin64'
Push-Location $jobPath
try {
 Assert-EqualFiles 'board.sdc' "$root/fit/inputs/board.sdc"
 Copy-Item -LiteralPath "$root/sync/board.sdc" -Destination board.sdc
 & "$q/quartus_sta.exe" board *> "$out/sta.log"
 if($LASTEXITCODE){throw 'STA failed'}
 Copy-Item -LiteralPath output_files/board.sta.summary,output_files/board.sta.rpt -Destination $out
 & "$q/quartus_sta.exe" -t io.tcl *> "$out/psram-timing.log"
 if($LASTEXITCODE){throw 'PSRAM timing failed'}
 Copy-Item -LiteralPath kirby1023-io.tsv -Destination "$out/io.tsv"
 & "$q/quartus_sta.exe" -t sram.tcl sram.tsv *> "$out/sram-timing.log"
 if($LASTEXITCODE){throw 'SRAM timing failed'}
 Copy-Item -LiteralPath sram.tsv -Destination $out
} finally {
 Pop-Location
}
