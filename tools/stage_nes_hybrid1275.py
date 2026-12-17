# SPDX-License-Identifier: MIT
"""Use 1160's transaction throughout. No dynamic reconfiguration or new opcodes."""
from pathlib import Path
import shutil, sys, subprocess
from nes_delta231 import BASE,once
from build_nes_sram1211 import build

OUT=BASE/'probes/nes-window1275'
OLD=BASE/'probes/nes-cart1160'
BOARD=BASE/'probes/nes-cart1104/fit-m4b/inputs'
FW=Path(__file__).resolve().parents[1]/'src/nes/firmware'
def stage(root,mode):
    dest=root/mode/'link'
    if dest.exists():raise FileExistsError(dest)
    shutil.copytree(OLD/mode/'link',dest,ignore=shutil.ignore_patterns("build*.log","size.log","*.lst"))
    src=dest/'src'
    f=src/'nes_planner211.c'
    s=once(f.read_text(),' unsigned next_offer=3;',""" extern bool nes_project1275(const struct nes_native165 *,struct nes_native_video165 *,struct nes_resident211 *);
 bool direct1275=nes_project1275(s,p,resident);
 unsigned next_offer=3;""")
    f.write_text(once(s,'  uint64_t exceptional=0;',(FW/'nes_project1275.inc').read_text()+'\n  uint64_t exceptional=0;'))
    f=src/'nes_resident211.c'
    f.write_text(f.read_text()+'\n'+(FW/'nes_lookup1275.inc').read_text())
    # Keep the original libc, except the compact newlib qsort used in 1246.
    tool=BASE/'.tools/arm-gnu-toolchain-13.3.rel1/arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-eabi'
    lib=tool/'lib/gcc/arm-none-eabi/13.3.1/thumb/v7e-m+fp/hard/libg_nano.a'
    subprocess.run([tool/'bin/arm-none-eabi-ar.exe','x',lib,'libc_a-qsort.o'],cwd=src,check=True)
    mk=src/'Makefile'
    mk.write_text(once(mk.read_text(),'$(TARGET)-intermediate.elf : $(OBJ)','$(TARGET)-intermediate.elf : $(OBJ) libc_a-qsort.o'))
    for f in src.glob('nes_*.c'):
        s=f.read_bytes()
        for prefix in (b'debug',b'DEBUG',b'edition='):
            s=s.replace(prefix+b'1160',prefix+b'1275')
        f.write_bytes(s)
    f=src/'nes_runtime_board165.inc'
    if mode=='debug':f.write_text(once(f.read_text(),'buf[1]=1160;', 'buf[1]=1275;'))
if __name__=='__main__':
    root=Path(sys.argv[1])
    if sys.argv[2]=='fit':raise SystemExit(build(root,lambda b:shutil.copytree(BOARD,b)))
    for m in sys.argv[2:]:stage(root,m)
