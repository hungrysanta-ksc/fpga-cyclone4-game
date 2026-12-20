# SPDX-License-Identifier: MIT
"""Share mapper 165 PRG, ROM/RAM selection, and checkpoint layout across both CHR ROM sizes."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1339'
PRIOR=PROBES/'nes-window1338'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1092/route-m165/inputs'
LARGE=PROBES/'nes-cart1092/route-m165x/inputs'
TREE='sh2u'
NAME='nes-sh2u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (SMALL/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    bind_geometry(b,'sh','ce','8e','8e',shared_save_id=True)
    edit(b/'nes_rom_loader.sv',('input wire mem_clk,reset,','input wire sh_small,mem_clk,reset,'),
         ("total=20'hc0000","total={1'b1,!sh_small,sh_small,17'd0}"),
         ("loaded_bytes[19:8]==12'hbff","loaded_bytes[19:8]=={2'b10,!sh_small,9'h1ff}"),
         ("phase[RECEIVE] && loaded_bytes<total","phase[RECEIVE] && !count_complete"))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire sh_small,'),
         ("check_address < 20'hc0000","!check_address[19] || !(check_address[18] || (sh_small && check_address[17]))"),
         ('nes_rom_loader loader(', 'nes_rom_loader loader(.sh_small(sh_small),'))
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire sh_small,'),
         ("loaded_bytes!=20'hc0000","loaded_bytes!={1'b1,!sh_small,sh_small,17'd0}"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire sh_small,'),
         ("20'h3ffff","{2'b0,!sh_small,17'h1ffff}"))
    # Keep full bank registers and the literal zero test, including $80 -> ROM 0
    # on small images. Both geometries share physical page 59 for the RAM window.
    edit(b/'cart_nrom.sv',
         ('MMC3 mapper(', 'MMC3 mapper(.wide_chr(chr_mask[17]),'),
         ('module MMC3 (', 'module MMC3 (input wire wide_chr,'),
         ("((v[7:2]>=58) ? 6'd58 : v[7:2])",
          "((wide_chr && v[7:2]>=58) ? 6'd58 : {wide_chr & v[7],v[6:2]})"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire sh_small,'),
         ("ppumem_addr<22'h23b000","ppumem_addr<22'h23b000 && !(sh_small && ppumem_addr[17])"),
         ("ppu_prefetch_address<22'h23b000","ppu_prefetch_address<22'h23b000 && !(sh_small && ppu_prefetch_address[17])"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m165\0"',r'"sh2u\0"'),
             ('id==0x8e && nes_cart_bytes==0xc0000 ? "m165x" : board','board'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=nes_board_id==0x8e ? 0xce : '))
        edit(s/'nes_mmc479.h',('nes_board_id==0x89 ? (nes_cart_bytes==0x20000u',
             'nes_board_id==0x8e ? (nes_cart_bytes==0xa0000u ? 68u : 64u) : nes_board_id==0x89 ? (nes_cart_bytes==0x20000u'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1338')
                    data=data.replace(prefix+b'1338',prefix+b'1339')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
