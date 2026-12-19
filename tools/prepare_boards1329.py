# SPDX-License-Identifier: MIT
"""Combine fixed 128 KiB PRG MMC1 profiles with 32 or 128 KiB CHR ROM."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1329'
PRIOR=PROBES/'nes-window1328'
BASE=PRIOR/'arm01'
LARGE=PROBES/'nes-cart1128/fit-s1rom/inputs'
SMALL=PROBES/'nes-cart1146/addr-ser32/inputs'
TREE='s1u'
NAME='nes-s1u.bi3'


def board(dst):
    # This input tree also checks the last pixel before replacing a disabled
    # line with its backdrop. Preserve its address pin timing constraint.
    b=dst/TREE
    shutil.copytree(SMALL,b)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hae,","snapshot<={8'h94,",2))
    bind_geometry(b,'s1','c5','94','ae')
    edit(b/'nes_rom_boot.sv',
         ('module nes_rom_boot(', 'module nes_rom_boot(input wire s1_small,'),
         ('loader(.check_loaded','loader(.s1_small(s1_small),.check_loaded'),
         ("check_address < 20'h28000","check_address < (s1_small ? 20'h28000 : 20'h40000)"))
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire s1_small,'),
         ("loaded_bytes!=20'h28000","loaded_bytes!=(s1_small ? 20'h28000 : 20'h40000)"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire s1_small,load_begin,'),
         ("total=20'h28000","total=s1_small ? 20'h28000 : 20'h40000"),
         ("count_complete<=loaded_bytes==total-1'b1;",
          "count_complete<=loaded_bytes==(s1_small ? 20'h27fff : 20'h3ffff);"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire s1_small,'),
         ("20'h07fff","s1_small ? 20'h07fff : 20'h1ffff"))
    # Mask physical CHR pins, never the serial registers or their saved copy.
    edit(b/'cart_nrom.sv',
         ("22'h200000 | chr[14:0]","22'h200000 | (chr & chr_mask[16:0])"),
         ("22'h200000 | prediction[14:0]","22'h200000 | (prediction & chr_mask[16:0])"),
         ('and 32 KiB CHR ROM','and 32 or 128 KiB CHR ROM'))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire s1_small,'),
         ("22'h208000", "(s1_small ? 22'h208000 : 22'h220000)",2))


def arm(dst,compact=True):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"s1rom\0"',r'"s1u\0"'),(r'"ser32\0"',r'"s1u\0"'))
        ident=s/'nes_run136.inc'
        if compact:
            # Return the original logical ID outside the shared families.
            # Keep the pre-BEGIN probe separate from post-bind verification.
            first=next(x for x in ident.read_text().splitlines() if 'if(!sd_query_id(io,&s,' in x and '0xc4:' in x)
            edit(ident,(first,""" static const unsigned char family[0xb4-0x94]={
  [0x94-0x94]=0xc5,[0x97-0x94]=0xbf,[0x98-0x94]=0xbf,[0x9d-0x94]=0xc4,
  [0x9e - 0x94]=0xbf,[0x9f-0x94]=0xbc,[0xa0-0x94]=0xbc,[0xa8-0x94]=0xc1,
  [0xa9-0x94]=0xc0,[0xab-0x94]=0xba,[0xac-0x94]=0xba,[0xad-0x94]=0xc4,
  [0xae - 0x94]=0xc5,[0xb0-0x94]=0xc4,[0xb1-0x94]=0xc2,[0xb3-0x94]=0xc2
 };
 unsigned index=nes_board_id-0x94u;
 unsigned initial=index<sizeof family ? family[index] : 0;
 if(!sd_query_id(io,&s,initial ? initial : nes_board_id)||s.flags||s.count)return false;"""))
        else:
            edit(ident,('0xc4:nes_board_id','0xc4:(nes_board_id==0x94||nes_board_id==0xae)?0xc5:nes_board_id'))
        edit(s/'nes_mmc479.h',('nes_board_id==0xb1 ? 68u : nes_board_id==0xb3 ? 64u',
            '(nes_board_id==0xb1||nes_board_id==0xae) ? 68u : (nes_board_id==0xb3||nes_board_id==0x94) ? 64u'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1328')
                    data=data.replace(prefix+b'1328',prefix+b'1329')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm,'branches':lambda dst:arm(dst,False)}[sys.argv[2]](OUT/sys.argv[1])
