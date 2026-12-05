param([switch]$Slot)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/..").Path
$out=(Resolve-Path "$repo/../probes/nes-fire1084").Path
$py="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
$save="$env:USERPROFILE/Downloads/885f3408-a0000-1b-Fire Emble.nsv"
if($Slot){
    foreach($mode in '--bus','--full'){
        & $py -B "$PSScriptRoot/replay_fire1082.py" $save --board "$out/board" --out $out $mode
        if($LASTEXITCODE){throw "slot verification $mode"}
    }
}else{
    foreach($edition in 1083,1084){
        & $py -B "$PSScriptRoot/replay_fire1082.py" $save --board "$repo/../probes/nes-fire$edition/board" --out $out --read-edge
        if($LASTEXITCODE){throw "edge verification $edition"}
    }
}
