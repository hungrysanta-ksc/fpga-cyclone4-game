# SPDX-License-Identifier: MIT
"""Share the 128+128 KiB VRC4e and VRC4b images without changing slot IDs."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1325'
PRIOR=PROBES/'nes-window1324'
BASE=PRIOR/'arm01'
VRC4E=PROBES/'nes-cart1148/route-v23s/inputs'
VRC4B=PROBES/'nes-cart1149/address-vrc4b/inputs'
TREE='v4u'
NAME='nes-v4u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(VRC4B,b)
    # The BEGIN selector is wiring only. No memory geometry changes.
    bind_geometry(b,'vrc','c2','b3','b1',selector_only=True)
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire vrc_small,'),
         (".mapper_flags(64'd4)",".mapper_flags({49'd0,vrc_small,14'd4})"))
    # Borrow the CHR read/modify/write port while the CPU is paused,
    # as on the 256 KiB VRC4e. The two PPU ports stay independent.
    edit(b/'cart_nrom.sv',
         ('.state_reg(SaveStateBus_Adr)', '.vrc4e(flags[14]),.checkpoint(Savestate_MAPRAMactive),.state_reg(SaveStateBus_Adr)'),
         ('input wire state_write,','input wire vrc4e,checkpoint,state_write,'),
         ('wire a0=cpu[1], a1=cpu[0];','wire a0=vrc4e ? cpu[2] : cpu[1], a1=vrc4e ? cpu[3] : cpu[0];'),
         ('wire [7:0] next_pattern=', """wire [7:0] shared_pattern=patterns[checkpoint ? state_lane : index];
   wire [7:0] next_pattern="""),
         ('patterns[index][3:0]','shared_pattern[3:0]'),
         ('patterns[index][7:4]','shared_pattern[7:4]'),
         (' : patterns[state_lane];',' : shared_pattern;'),
         ("prescaler<=prescaler<=3 ? prescaler+9'd338 : prescaler-9'd3;",
          "prescaler<=prescaler + ((prescaler<=3) ? 9'd338 : 9'd509);"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"v23s\0"',r'"v4u\0"'),(r'"vrc4b\0"',r'"v4u\0"'))
        edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (',
             '#define NES_BEGIN_SIZE (nes_board_id==0xb1 ? 68u : nes_board_id==0xb3 ? 64u : '))
        edit(s/'nes_run136.inc',('0xc1:nes_board_id','0xc1:(nes_board_id&0xfd)==0xb1?0xc2:nes_board_id'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1324')
                    data=data.replace(prefix+b'1324',prefix+b'1325')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
