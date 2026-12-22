# SPDX-License-Identifier: MIT
"""Share the MMC5 CHR-ROM board for 256+128 and 512+512 KiB cartridges."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1345'
PRIOR=PROBES/'nes-window1344'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1114/fit-ex5s/inputs'
LARGE=PROBES/'nes-cart1157/fit-m5z-slim/inputs'
TREE='m5r'
NAME='nes-m5r.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (b/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    # Reuse short_prg down the loader and epoch paths. The synchronized
    # copy selects the NES masks and the mapper RAM policy until reset.
    edit(b/'nes_rom_spi.sv',('reg short_prg,load_begin','reg load_begin'),
         ('short_prg<=0;',''),('short_prg<=pending_arg[2];',''),("((arg&8'hfe)!=2)","(arg!=2 && arg!=3)"))
    edit(b/'nes_spi_boot.sv',('wire short_prg,load_begin','wire load_begin'),
         ('.short_prg(short_prg),','',2),('boot(.check_enable','boot(.short_prg(mz_small),.check_enable'))
    bind_geometry(b,'mz','d3','b7','9c',selector_only=True)
    edit(b/'nes_rom_loader.sv',
         ("total=22'h100000","total=short_prg ? 22'h060000 : 22'h100000"),
         ('loaded_bytes<total','!count_complete'),
         ('pattern=loaded_bytes[19]', 'pattern=short_prg ? loaded_bytes[18] : loaded_bytes[19]'),
         ("{pattern,2'b00,loaded_bytes[18:0]}","{pattern,2'b00,!short_prg && loaded_bytes[18],loaded_bytes[17:0]}"),
         ("loaded_bytes[20:8]==13'h0fff","loaded_bytes[20:8]==(short_prg ? 13'h05ff : 13'h0fff)"))
    edit(b/'nes_rom_boot.sv',
         ("address_valid=check_address<22'h100000","address_valid=short_prg ? check_address<22'h060000 : check_address<22'h100000"),
         ('pattern=check_address[19]','pattern=short_prg ? check_address[18] : check_address[19]'),
         ("{pattern,2'b00,check_address[18:0]}","{pattern,2'b00,!short_prg && check_address[18],check_address[17:0]}"),
         ('{raw_check_address[20:19],raw_check_address[21],raw_check_address[18:0]}',
          "short_prg ? {raw_check_address[20:18],raw_check_address[21],raw_check_address[17:0]} :\n    {raw_check_address[20:19],raw_check_address[21],raw_check_address[18:0]}"))
    edit(b/'nes_source_epoch207.sv',("loaded_bytes!=22'h100000","loaded_bytes!=(short_prg ? 22'h060000 : 22'h100000)"))
    edit(b/'nes_probe.sv',('module nes_probe(','module nes_probe(input wire mz_small,'),
         ("21'h07ffff","{2'b00,!mz_small,18'h3ffff}"),("20'h7ffff","{1'b0,{2{!mz_small}},17'h1ffff}"))
    edit(b/'cart_nrom.sv',
         ("work_ram ? {12'h1e0,prg_ain[12:0]}","work_ram ? (prg_mask[18] ? {12'h1e0,prg_ain[12:0]} : 25'h3fffff)"),
         ('work_ram && (!prg_write','work_ram && prg_mask[18] && (!prg_write'),
         ("{6'd0,prg[18:0]}","{6'd0,prg[18]&prg_mask[18],prg[17:0]}"),
         ("| chr[18:0]", "| (chr[18:0]&chr_mask[18:0])"),
         ("| prediction[18:0]", "| (prediction[18:0]&chr_mask[18:0])"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"ex5s\0"',r'"m5r\0"'),(r'"m5z\0"',r'"m5r\0"'))
        edit(s/'nes_run136.inc',('family[0xb4-0x94]={','family[0xb8-0x94]={\n  [0x9c-0x94]=0xd3,[0xb7-0x94]=0xd3,'))
        edit(s/'nes_mmc479.h',('nes_board_id==0x85||','nes_board_id==0x9c||nes_board_id==0x85||'),
             ('nes_board_id==0x8f||','nes_board_id==0xb7||nes_board_id==0x8f||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1344')
                    data=data.replace(prefix+b'1344',prefix+b'1345')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
