# SPDX-License-Identifier: MIT
"""Check the actual M4 raw-plane helper against independent pixel decoding."""
import argparse,json,shutil,subprocess
from pathlib import Path
from probe_nes_arm264 import ARM,BASE,ROOT,UC_HOOK_CODE


def run(out):
    out.mkdir()
    shutil.copyfile(ROOT/'tools/nes_raw1199.h',out/'nes_raw1199.h')
    (out/'raw.c').write_text('#include <stdint.h>\n#include "nes_raw1199.h"\nvoid run1199(uint8_t *p,const uint8_t *s,unsigned y){raw1199(p,s,y);}\nvoid io259(void){} void trace259(void){}\n')
    (out/'layout.ld').write_text('SECTIONS { . = 0x08000000; .text : { *(.text*) *(.rodata*) } }')
    tool=BASE/'.tools/arm-gnu-toolchain-13.3.rel1/arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-eabi/bin/arm-none-eabi-gcc.exe'
    r=subprocess.run([str(tool),'-Os','-mthumb','-mcpu=cortex-m4','-Wall','-Wextra','-Werror','-nostdlib','-Wl,-T,layout.ld,-e,run1199','raw.c','-o','raw.elf'],cwd=out,capture_output=True)
    (out/'build.log').write_bytes(r.stdout+r.stderr);assert r.returncode==0
    arm=ARM(out/'raw.elf',None);arm.uc.hook_del(arm.instruction_hook)
    arm.uc.hook_add(UC_HOOK_CODE,lambda uc,*_:uc.emu_stop(),begin=0x0800fff0,end=0x0800fff0)
    cases=0
    for slot in range(8):
      for color in range(64):
       for shift in range(8):
        pixels=bytes((color if x%8==shift else (x*13+color*7)&63) for x in range(256))
        before=bytes((i*17+3)&255 for i in range(2080))
        arm.uc.mem_write(0x20000000,before);arm.uc.mem_write(0x20002000,pixels)
        arm.call('run1199',[0x20000010,0x20002000,slot])
        actual=bytes(arm.uc.mem_read(0x20000000,len(before)))
        expected=bytearray(before)
        for tile in range(32):
         for plane in range(8):
          expected[16+tile*64+(plane//2)*16+slot*2+plane%2]=sum((((64+pixels[tile*8+x])>>plane)&1)<<(7-x) for x in range(8))
        assert actual==expected,(slot,color,shift)
        cases+=1
    report=dict(pass_cases=cases,slots=8,colors=64,pixel_positions=8,unwritten_rows_and_guards_preserved=True)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);run(p.parse_args().out.resolve())
