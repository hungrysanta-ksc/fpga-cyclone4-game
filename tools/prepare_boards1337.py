# SPDX-License-Identifier: MIT
"""Share the 256+128 KiB MMC4 and mapper 190 layouts, retaining both save IDs."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1337'
PRIOR=PROBES/'nes-window1336'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1092/route-m190/inputs'
LARGE=PROBES/'nes-cart1092/route-m10/inputs'
TREE='mdu'
NAME='nes-mdu.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (SMALL/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    bind_geometry(b,'md','cc','7e','7f',selector_only=True)
    # Same physical dimensions and checkpoint word 32. The bound mode
    # selects the existing iNES mapper flags, including the capture tap.
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire md_small,'),
         (".mapper_flags(64'h000a)",".mapper_flags(md_small ? 64'h00be : 64'h000a)"))
    edit(b/'rtl/nes.v',('(prg_addr[15:12]>=11);',
         '(mapper_flags[2] ? (prg_addr[15] && prg_addr[13]) : (prg_addr[15:12]>=11));'))
    edit(b/'cart_nrom.sv',('nes_cart1086 #(.MAPPER(10)) cartridge(', 'nes_cart1086 cartridge(.is_m190(flags[2]),'),
         ('Each fitted board selects one decoder.', 'BEGIN selects the decoder until reset.'),
         ('module nes_cart1086 #(parameter integer MAPPER=10)(', 'module nes_cart1086(input wire is_m190,'),
         ('MAPPER==10','!is_m190',12))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m190\0"',r'"mdu\0"'),(r'"m10\0"',r'"mdu\0"'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=(nes_board_id==0x7e || nes_board_id==0x7f) ? 0xcc : '))
        edit(s/'nes_mmc479.h',('nes_board_id==0x86||','nes_board_id==0x7f||nes_board_id==0x86||'),
             ('nes_board_id==0x80||','nes_board_id==0x7e||nes_board_id==0x80||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1336')
                    data=data.replace(prefix+b'1336',prefix+b'1337')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
