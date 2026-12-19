# SPDX-License-Identifier: MIT
"""MMC1 CHR RAM, single 8 KiB WRAM, 256 KiB or 512 KiB PRG."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry
from prepare_boards1333 import program

OUT=PROBES/'nes-window1334'
PRIOR=PROBES/'nes-window1333'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1092/route-m1/inputs'
LARGE=PROBES/'nes-cart1136/fit-su/inputs'
TREE='ms'
NAME='nes-ms.bi3'


def cross(dst):
    from check_cart1102 import menu
    for name,base,other in [('m1',SMALL,LARGE),('su',LARGE,SMALL)]:
        shutil.copytree(base,dst/name)
        shutil.copyfile(other/'sink-program.hex',dst/name/'sink-program.hex')
    for name in ('m1','su'):
        menu(dst,[name],settle=name=='m1',client_root=PROBES)
        for f in dst.glob('menu-*.log'):
            shutil.copyfile(f,dst/(name+'-'+f.name))


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (b/'sink-program.hex').read_bytes()==(PRIOR/'trial01/f7u/sink-program.hex').read_bytes()
    (b/'sink-program.hex').write_bytes((program().hex('\n')+'\n').encode())
    bind_geometry(b,'ms','c9','8f','85')
    size="(ms_small ? 20'h40000 : 20'h80000)"
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire ms_small,'),
         ('exactly 512 KiB','256 or 512 KiB'),
         ("loaded_bytes!=20'h80000","loaded_bytes!="+size))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire ms_small,'),
         ('loader(.check_loaded','loader(.ms_small(ms_small),.check_loaded'),
         ("check_address < 20'h80000","!check_address[19] && !(ms_small && check_address[18])"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire ms_small,load_begin,'),
         ("wire [19:0] total=20'h80000;", "wire [19:0] total="+size+";"),
         ("loaded_bytes<total","!count_complete"),
         ("loaded_bytes[19:8]==12'h7ff","loaded_bytes[19:8]=={1'b0,!ms_small,10'h3ff}"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire ms_small,'),
         ("21'h07ffff","{2'b00,!ms_small,18'h3ffff}"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire ms_small,'),
         ("cpumem_addr<25'h80000","!(|cpumem_addr[24:19]) && !(ms_small && cpumem_addr[18])"))
    edit(b/'cart_nrom.sv',("{6'd0,outer_prg}","{6'd0,outer_prg[18] & prg_mask[18],outer_prg[17:0]}"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m1\0"',r'"ms\0"'),(r'"su\0"',r'"ms\0"'))
        edit(s/('nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'),
             ('/sd2snes/nes-su.bi3','/sd2snes/nes-ms.bi3'))
        edit(s/'nes_run136.inc',('unsigned initial=nes_board_id==0x93','unsigned initial=(nes_board_id==0x85 || nes_board_id==0x8f) ? 0xc9 : nes_board_id==0x93'))
        edit(s/'nes_mmc479.h',('nes_board_id==0xa6||','nes_board_id==0x85||nes_board_id==0xa6||'),
             ('nes_board_id==0x93||','nes_board_id==0x8f||nes_board_id==0x93||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1333')
                    data=data.replace(prefix+b'1333',prefix+b'1334')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'cross':cross,'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
