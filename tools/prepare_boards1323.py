# SPDX-License-Identifier: MIT
"""Bandai 159. Keep the two on-disk register layouts and 128-byte serial RAM."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1323'
PRIOR=PROBES/'nes-window1322'
BASE=PRIOR/'trial01'
SMALL=PROBES/'nes-cart1135/ram-b159/inputs'
LARGE=PROBES/'nes-cart1142/fit-b159x/inputs'
TREE='b159u'
NAME='nes-b159u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    bind_geometry(b,'band','c0','a9','a9',shared_save_id=True)
    size="(band_small ? 20'h60000 : 20'h80000)"
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire band_small,'),
         ("loaded_bytes!=20'h80000","loaded_bytes!="+size))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire band_small,'),
         ('loader(.check_loaded','loader(.band_small(band_small),.check_loaded'),
         ("check_address < 20'h80000","!check_address[19] && !(band_small && &check_address[18:17])"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire band_small,load_begin,'),
         ("wire [19:0] total=20'h80000;", "wire [19:0] total="+size+";"),
         ("loaded_bytes<total","!count_complete"),
         ("loaded_bytes==total-1'b1","&loaded_bytes[16:0] && loaded_bytes[18:17]=={1'b1,!band_small}"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire band_small,'),
         ("20'h3ffff","{2'b00,!band_small,17'h1ffff}"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire band_small,'),
         ("22'h240000", "(band_small ? 22'h220000 : 22'h240000)",2))
    # PRG and mirroring live above the eight 7-bit banks in old small slots.
    # In the 8-bit format they have their own word. Do not write them twice.
    edit(b/'cart_nrom.sv',
         ('wire [63:0] state0=chr;',"""wire narrow=!chr_mask[17];
 wire [55:0] packed_chr;
 wire [63:0] restored_chr;
 genvar n;
 generate for(n=0;n<8;n=n+1)begin: bank_state
   assign packed_chr[7*n+:7]=chr[8*n+:7];
   assign restored_chr[8*n+:8]={1'b0,SaveStateBus_Din[7*n+:7]};
 end endgenerate
 wire [63:0] state0=narrow ? {2'd0,mirror,bank,packed_chr} : chr;"""),
         ('SaveStateBus_Adr==34 ?', 'SaveStateBus_Adr==34 && !narrow ?'),
         ('32:chr<=SaveStateBus_Din;',"""32:begin
    chr<=narrow ? restored_chr : SaveStateBus_Din;
    if(narrow){mirror,bank}<=SaveStateBus_Din[61:56];
   end"""),
         ('34:{mirror,bank}', '34:if(!narrow){mirror,bank}'),
         ('+:8]<=prg_din;', '+:8]<=prg_din & chr_mask[17:10];'),
         ("4'h8,hint,", "4'h8,hint & chr_mask[17:10],"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"b159\0"',r'"b159u\0"'),
             ('    if(id==0xa9 && nes_cart_bytes==0x80000u)board="b159x";',''))
        loader='nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'
        # The ambiguous legacy iNES route enters the loader with the 16/5
        # filename. CRC resolves its logical id only after menu selection.
        edit(s/loader,(' if(nes_board_id==0xa9 && NES_CART_BYTES==0x80000u)image="/sd2snes/nes-b159x.bi3";',
                       ' if(nes_board_id==0xa9)image="/sd2snes/nes-b159u.bi3";'))
        edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (NES_MT',
             '#define NES_BEGIN_SIZE (nes_board_id==0xa9 ? (nes_cart_bytes==0x60000u ? 68u : 64u) : NES_MT'))
        edit(s/'nes_run136.inc',('0xbf:nes_board_id','0xbf:nes_board_id==0xa9?0xc0:nes_board_id'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1322')
                    data=data.replace(prefix+b'1322',prefix+b'1323')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
