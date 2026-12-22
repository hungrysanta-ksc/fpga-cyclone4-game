# SPDX-License-Identifier: MIT
"""Bind the stock MMC3 7C and 8B ROMs, including power-on mirroring."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1347'
PRIOR=PROBES/'nes-window1345'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1102/fit-m4-32-04/inputs'
LARGE=PROBES/'nes-cart1102/fit-chrrom-03/inputs'
TREE='mc3'
NAME='nes-mc3.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (b/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    # The smaller loader selects the reply lane after both bytes are registered.
    # Retain the large PPU's deterministic power-up on both geometries.
    for path in ('nes_rom_physical.sv','nes_rom_spi.sv'):
        shutil.copyfile(SMALL/path,b/path)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h8b,","snapshot<={8'h7c,",2))
    bind_geometry(b,'mc','d4','7c','8b')
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire mc_small,'),
         ("loaded_bytes!=20'hc0000","loaded_bytes!=(mc_small ? 20'h60000 : 20'hc0000)"))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire mc_small,'),
         ('loader(.check_loaded','loader(.mc_small(mc_small),.check_loaded'),
         ("check_address < 20'hc0000","check_address < (mc_small ? 20'h60000 : 20'hc0000)"),
         ('check_address[19] ?', '(mc_small ? check_address[18] : check_address[19]) ?'),
         ("(22'h200000 | check_address[17:0])","{4'b1000,!mc_small && check_address[17],check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h80000 : 20'd0) | raw_check_address[18:0]",
          "{!mc_small && raw_check_address[21],mc_small ? raw_check_address[21] : raw_check_address[18],raw_check_address[17:0]}"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire mc_small,load_begin,'),
         ("wire [19:0] total=20'hc0000;", """wire [19:0] total=mc_small ? 20'h60000 : 20'hc0000;
 wire pattern=mc_small ? loaded_bytes[18] : loaded_bytes[19];"""),
         ('loaded_bytes<total','!count_complete'),
         ('loaded_bytes==total-1\'b1',"(&loaded_bytes[16:0]) && loaded_bytes[19:17]==(mc_small ? 3'b010 : 3'b101)"),
         ("loaded_bytes[19]?22'h200000+{4'd0,loaded_bytes[17:0]}:{2'd0,loaded_bytes}",
          "{pattern,2'b00,!mc_small && loaded_bytes[18],loaded_bytes[17:0]}"),
         ('loaded_bytes[19]?', 'pattern?',3))
    edit(b/'nes_probe.sv', ('module nes_probe(', 'module nes_probe(input wire mc_small,'),
         ("21'h07ffff","{2'b00,!mc_small,18'h3ffff}"),
         ("20'h3ffff","{2'b00,!mc_small,17'h1ffff}"))
    edit(b/'cart_nrom.sv',
         ("22'h03ffff","{2'd0,chr_mask}",2),("21'h7ffff","prg_mask"),
         (".flags(32'd4)",".flags({17'd0,~prg_mask[18],14'd4})"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire mc_small,'),
         ("25'h80000", "(mc_small ? 25'h40000 : 25'h80000)"),
         ("22'h240000", "(mc_small ? 22'h220000 : 22'h240000)",2))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"chrrom\0"',r'"mc3\0"'),(r'"m4-32\0"',r'"mc3\0"'))
        edit(s/'nes_run136.inc',('unsigned initial=','unsigned initial=(nes_board_id==0x7c || nes_board_id==0x8b) ? 0xd4 : '))
        edit(s/'nes_mmc479.h',('nes_board_id==0x9c||','nes_board_id==0x8b||nes_board_id==0x9c||'),
             ('nes_board_id==0xb7||','nes_board_id==0x7c||nes_board_id==0xb7||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1345')
                    data=data.replace(prefix+b'1345',prefix+b'1347')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
