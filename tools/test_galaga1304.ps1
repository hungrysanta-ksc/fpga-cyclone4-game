$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$bin='C:/altera_standard/25.1std/questa_fse/win64'
if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port | Where-Object {$_ -in 18000,18001,18002}) { throw 'Port busy' }
$folder=Join-Path $root 'probes/nes-window1304'
$python="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$job=Join-Path $folder 'exercise.ps1'
@"
Set-Location -LiteralPath '$PSScriptRoot'
& '$python' -B -X utf8 -c "import test_galaga1303 as t,shutil; t.OUT=t.OUT.with_name('nes-window1304'); shutil.copytree(t.OUT.with_name('nes-window1303')/'nr0',t.OUT/'nr0',dirs_exist_ok=True); t.exercise()" *> '$folder/exercise.log'
exit `$LASTEXITCODE
"@ | Set-Content $job -Encoding utf8
& "$root/probes/questa-license/probe_float.ps1" -RunOnly -AfterSmokeScript $job -QuestaBin $bin *> $null
if ($LASTEXITCODE) {throw 'Stage 1 checkpoint test failed. Inspect exercise.log'}
