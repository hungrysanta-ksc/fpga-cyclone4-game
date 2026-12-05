param([string[]]$Boards,[int]$Jobs=4)
$ErrorActionPreference='Stop'
$tools=$PSScriptRoot
$work=Join-Path (Split-Path (Split-Path $tools)) 'probes/nes-cart1092'
$Boards | ForEach-Object -Parallel {
  $ErrorActionPreference='Stop'
  $n=$_
  $d=Join-Path $using:work $n
  $folder=if($n -eq 'sx16'){'shared-sx16'}else{"route-$n"}
  $o=Join-Path $using:work $folder
  try {
    if($n -in 'm10','m190','m165x','ex5','m21','m165','vrc6'){
      & "$using:tools/fit_nes_kirby1027.ps1" -Board $d -Out $o -KeepInputs
    }else{
      $sram=$n -notin '192','191'
      & "$using:tools/fit_ff3_display1037.ps1" -Board $d -Report $o -ExportPSRAM -ExportSRAM:$sram -KeepInputs
    }
    "$n complete"
  }catch{
    "$n failed $_" | Set-Content "$using:work/$n-failure.txt"
    "$n failed $_"
  }
} -ThrottleLimit $Jobs
