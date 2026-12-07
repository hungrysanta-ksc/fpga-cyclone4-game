param([ValidateSet('debug','release')][string]$Mode,[ValidateSet(1082,1083,1084,1085,1086,1087,1088,1089,1090,1091,1092,1095,1096,1097,1098,1099,1100,1101,1102,1103,1104,1105,1106,1107,1108,1109,1110,1111,1112,1113,1114,1115,1116,1117,1118,1119,1120,1121,1122,1123,1124,1125,1126,1127,1128,1129,1130,1131,1132,1133,1134,1135,1136,1137,1138,1139,1140,1141,1142,1143,1144,1145,1146,1147,1148,1149,1150,1151,1152,1153,1154,1155,1156,1157,1158,1159,1160)][int]$Edition=1082)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$topic = if ($Edition -ge 1086) {'cart'} elseif ($Edition -eq 1085) {'surom'} else {'fire'}
$link = Join-Path $root "probes/nes-$topic$Edition/$Mode/link"
$arm = Join-Path $root '.tools/arm-gnu-toolchain-13.3.rel1/arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-eabi'
$make = 'C:/altera_lite/25.1std/nios2eds/bin/gnu/H-x86_64-mingw32/bin/make.exe'
if ((Test-Path W:/) -or (Test-Path V:/)) {throw 'Build drive occupied'}
$priorPath = $env:PATH
& subst V: $arm
if ($LASTEXITCODE) {throw 'Cannot map toolchain'}
try {
    & subst W: $link
    if ($LASTEXITCODE) {throw 'Cannot map build directory'}
    try {
        $env:PATH='V:/bin;C:/Program Files/Git/usr/bin;C:/altera_lite/25.1std/questa_fse/gcc-7.4.0-mingw64vc16/bin;'+$priorPath
        Push-Location W:/src
        try {
            & $make -r CONFIG=config-mk3-stm32 AWK=awk BIN2C=../utils/bin2c.exe OBJDIR=obj-nes-100 DEPDIR=.dep-nes-100 'GBC_DIAG_CFLAGS=-DGBC_DIAGNOSTIC -DGBC_PROBE_G12 -DGBC_SAVE_G12 -DGBC_DUMP_G12' build *> (Join-Path $link "build$Edition.log")
            if ($LASTEXITCODE) {throw "ARM build failed. See build$Edition.log"}
        } finally {Pop-Location}
    } finally {& subst W: /D}
} finally {$env:PATH=$priorPath; & subst V: /D}
