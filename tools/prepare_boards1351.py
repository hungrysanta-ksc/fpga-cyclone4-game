# SPDX-License-Identifier: MIT
"""Bind MMC5 1 MiB PRG / 256 KiB CHR RAM cartridges at BEGIN."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1351'
PRIOR=PROBES/'nes-window1350'
BASE=PRIOR/'arm06'
SMALL=PROBES/'nes-cart1160/fit-gaidenH/inputs'
LARGE=PROBES/'nes-cart1160/fit-z2I/inputs'
TREE='m5w'
NAME='nes-m5w.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (b/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    bind_geometry(b,'mw','d7','b9','b8',selector_only=True)
    # One synchronized configuration drives CPU banking, file bounds and the walker.
    edit(b/'nes_live_joint.sv',('state_port(.boot_hold','state_port(.mw_small(mw_small),.boot_hold'),
         ('wire mw_mem;', ''),('(* preserve *) reg mw_meta,mw_small;',''),
         (' nes_checkpoint_spi #',' wire mw_mem;\n (* preserve *) reg mw_meta,mw_small;\n nes_checkpoint_spi #'))
    edit(b/'nes_probe.sv',('module nes_probe(','module nes_probe(input wire mw_small,'),
         ('.prg_mask(','.mw_small(mw_small),.prg_mask('))
    edit(b/'rtl/nes.v',('input  [20:0] prg_mask,','input mw_small, input [20:0] prg_mask,'),
         ('cart_top multi_mapper (','cart_top multi_mapper (.mw_small(mw_small),'),
         ('savestates savestates (','savestates savestates (.mw_small(mw_small),'))
    edit(b/'cart_nrom.sv',('localparam PAIR=1;', 'wire PAIR=!mw_small;'),
         ('module cart_top(', 'module cart_top(input wire mw_small,'),
         ('{wbank,prg_ain[12:0]}','{PAIR && wbank,prg_ain[12:0]}'))
    edit(b/'nes_checkpoint_spi.sv',('BOOT_HOLD=0)(', 'BOOT_HOLD=0)(input wire mw_small,'),
         (', WORDS=35553;', ';\n wire [25:0] state_end=BASE+(mw_small ? 26\'d69058 : 26\'d71106);'),
         ('stream_addr>=BASE+2*WORDS','stream_addr>=state_end'),
         ('index<16384','index<16384 && (!mw_small || !index[13])'))
    edit(b/'rtl/savestates.vhd',('clk                     : in','mw_small                : in std_logic;\n      clk                     : in'),
         ('constant size_header','signal size_header'),
         ('begin\n   -- All region','begin\n   size_header <= x"00010DC200000000" when mw_small=\'1\' else x"000115C200000000";\n   -- All region'),
         ('last_region_byte <= word_index', "last_region_byte <= word_index = 34528 when region=5 and mw_small='1' else word_index"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'm5g\000m5p\000',r'm5w\000'),('167,171};','167,167};'))
        edit(s/'nes_run136.inc',('family[0xb8-0x94]={','family[0xba-0x94]={\n  [0xb8-0x94]=0xd7,[0xb9-0x94]=0xd7,'))
        # Fixed geometries share one byte table. Header-dependent modes keep
        # their original per-cartridge computations below the lookup.
        h=s/'nes_mmc479.h'
        data=h.read_bytes().decode()
        start=data.index(' return (nes_board_id==0xaf',data.index('unsigned nes_begin_geometry('))
        end=data.index('nes_board_id==0x8e ?',start)
        edit(h,(data[start:end],""" static const unsigned char config[62]={
  [0x82-0x7c]=128,[0xaf-0x7c]=128,[0xad-0x7c]=80,[0xb1-0x7c]=76,
  [0xb3-0x7c]=72,[0x88-0x7c]=72,[0x96-0x7c]=72,[0x9b-0x7c]=72,
  [0x8b-0x7c]=68,[0x9c-0x7c]=68,[0x85-0x7c]=68,[0xb5-0x7c]=68,
  [0x7f-0x7c]=68,[0x86-0x7c]=68,[0xa6-0x7c]=68,[0xb2-0x7c]=68,
  [0xae - 0x7c]=68,[0xb8-0x7c]=68,[0xac-0x7c]=68,
  [0x7c-0x7c]=64,[0xb7-0x7c]=64,[0x8f-0x7c]=64,[0x84-0x7c]=64,
  [0x7e - 0x7c]=64,[0x80-0x7c]=64,[0x93-0x7c]=64,[0xa2-0x7c]=64,
  [0x94-0x7c]=64,[0xb9-0x7c]=64,[0xab-0x7c]=64
 };
 unsigned i=nes_board_id-0x7cu;
 if(i<sizeof config && config[i])return config[i];
 return ("""),('nes_board_id==0xab ? 64u : nes_board_id==0xac ? 68u : ',''))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1350')
                    data=data.replace(prefix+b'1350',prefix+b'1351')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
