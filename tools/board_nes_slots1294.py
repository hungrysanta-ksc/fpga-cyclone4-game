# SPDX-License-Identifier: MIT
"""M4B only. Keep all CPU, DMA and CHR arbitration guards on a nametable slot."""
import sys
import shutil
from build_nes_sram1211 import build
from stage_nes_hybrid1275 import BOARD, OUT, once

ROOT = OUT.with_name('nes-window1294')
STRIDE = OUT.with_name('nes-window1292')/'stride'


def stage(dst, visible=True):
    shutil.copytree(BOARD, dst)
    shutil.copyfile(STRIDE/'sink-program.hex', dst/'sink-program.hex')
    if visible:
        f = dst/'rtl/nes.v'
        f.write_text(once(f.read_text(),
            'assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
            '''// M4B only. Dots 1 and 2 fetch nametable data. Leave the existing
// CPU-hit gate and physical response bound in place, including in VBlank.
wire bg_name_slot = scanline_ppu<240 && !ppu_cycle[8] &&
                    (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=div_cpu==3 && (bg_name_slot ||
 (scanline_ppu>=242 && scanline_ppu<260)) &&'''))
        f = dst/'nes_native_arbiter165.sv'
        f.write_text(once(f.read_text(), 'NTSC/MMC3 vblank CPU-cache-hit slot',
                          'NTSC/M4B nametable or vblank CPU-cache-hit slot'))


def warm(dst):
    stage(dst)
    f = dst/'nes_live_joint.sv'
    f.write_text(once(f.read_text(), '.qualified_slot(native_fill_slot),',
                      ".visible1294(scanline<240),.qualified_slot(native_fill_slot),"))
    f = dst/'nes_direct206.sv'
    text = once(f.read_text(), 'input wire core_fault,qualified_slot,',
                'input wire visible1294,core_fault,qualified_slot,')
    text = once(text,'wire hr,nr,hc,nc;', '''wire hr,nr,hc,nc;
 // Keep the cold upload on the original slots until a checked retire.
 // nc also drains transport cancellation. Never revoke an accepted read.
 reg warm1294;
 always @(posedge nes_clk)
   if(nr || nc) warm1294<=0;
   else if(retire_commit && retire_permitted) warm1294<=1;''')
    f.write_text(once(text, '.qualified_slot(qualified_slot),',
                      '.qualified_slot(qualified_slot && (!visible1294 || warm1294)),'))


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True)
    sys.exit(build(ROOT/sys.argv[1], warm if sys.argv[2:]==['warm'] else stage))
