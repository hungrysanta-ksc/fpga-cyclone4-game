# SPDX-License-Identifier: MIT
"""Combine vertical MMC3 profiles with equal-sized PRG and CHR ROMs."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1331'
PRIOR=PROBES/'nes-window1330'
BASE=PRIOR/'arm02'
LARGE=PROBES/'nes-cart1132/fit-tf/inputs'
SMALL=PROBES/'nes-cart1139/fit-m4tv/inputs'
TREE='m4t'
NAME='nes-m4vt.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    # E8..EB share one response driver. Do not gate its pins with opcode bits 0/1.
    edit(b/'nes_plan_spi200.sv',
         ("wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
          "(* keep *) wire ours=command[7:2]==6'b111010;"))
    bind_geometry(b,'tv','c6','89','89',shared_save_id=True)
    edit(b/'nes_rom_boot.sv',
         ('module nes_rom_boot(', 'module nes_rom_boot(input wire tv_small,'),
         ('loader(.check_loaded','loader(.tv_small(tv_small),.check_loaded'),
         ("check_address < 20'h40000","~|check_address[19:18] && !(tv_small && check_address[17])"),
         ('check_address[17] ?', '(tv_small ? check_address[16] : check_address[17]) ?'),
         ("22'h200000 | check_address[16:0]","22'h200000 | {check_address[16] & ~tv_small,check_address[15:0]}"),
         ("(raw_check_address[21] ? 20'h20000 : 20'd0) | raw_check_address[16:0]",
          "{2'b0,raw_check_address[21] & ~tv_small,tv_small ? raw_check_address[21] : raw_check_address[16],raw_check_address[15:0]}"))
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire tv_small,'),
         ("loaded_bytes!=20'h40000","loaded_bytes!=(tv_small ? 20'h20000 : 20'h40000)"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire tv_small,load_begin,'),
         ("wire [19:0] total=20'h40000;", """wire [19:0] total=tv_small ? 20'h20000 : 20'h40000;
 wire writing_chr=tv_small ? loaded_bytes[16] : loaded_bytes[17];"""),
         ('loaded_bytes[17]?byte_address', 'writing_chr?byte_address',3),
         ("loaded_bytes[17]?22'h200000+{5'd0,loaded_bytes[16:0]}:{2'd0,loaded_bytes}",
          "{writing_chr,4'd0,loaded_bytes[16] & ~tv_small,loaded_bytes[15:0]}"),
         ("count_complete<=loaded_bytes==total-1'b1;",
          "count_complete<=loaded_bytes==(tv_small ? 20'h1ffff : 20'h3ffff);"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire tv_small,'),
         ("21'h01ffff","tv_small ? 21'h00ffff : 21'h01ffff"),
         ("20'h1ffff","tv_small ? 20'h0ffff : 20'h1ffff"))
    # Limit physical pins only. Preserve every MMC3 bank bit in snapshots.
    edit(b/'cart_nrom.sv',("21'h1ffff","prg_mask"),("22'h01ffff","chr_mask",2))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire tv_small,'),
         ("25'h20000", "(tv_small ? 25'h10000 : 25'h20000)"),
         ("22'h220000", "(tv_small ? 22'h210000 : 22'h220000)",2))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"tf\0"',r'"m4vt\0"'),
             ('    if(id==0x89 && nes_prg_bytes==65536)board="m4tv";',''))
        edit(s/'nes_run136.inc',('unsigned initial=index<sizeof family','unsigned initial=nes_board_id==0x89 ? 0xc6 : index<sizeof family'))
        edit(s/'nes_mmc479.h',('nes_board_id==0xa9 ? (nes_cart_bytes==0x60000u',
            'nes_board_id==0x89 ? (nes_cart_bytes==0x20000u ? 68u : 64u) : nes_board_id==0xa9 ? (nes_cart_bytes==0x60000u'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1330')
                    data=data.replace(prefix+b'1330',prefix+b'1331')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
