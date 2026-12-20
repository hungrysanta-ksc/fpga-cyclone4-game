# SPDX-License-Identifier: MIT
"""Share one MMC5 image across 512 KiB and 1 MiB PRG ROM profiles with CHR RAM."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1338'
PRIOR=PROBES/'nes-window1337'
BASE=PRIOR/'arm01'
SMALL=PROBES/'nes-cart1152/fit-m5s/inputs'
LARGE=PROBES/'nes-cart1092/route-m5/inputs'
TREE='m5u'
NAME='nes-m5u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (SMALL/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    bind_geometry(b,'mu','cd','84','b5')
    # The SPI checker, final byte and the admission fence must agree
    # before the first capture. Keep A19 live for the 1 MiB profile.
    edit(b/'nes_rom_loader.sv',('input wire mem_clk,reset,','input wire mu_small,mem_clk,reset,'),
         ("total=21'h100000","total={!mu_small,mu_small,19'd0}"),
         ("loaded_bytes[19:8]==12'hfff","loaded_bytes[19:8]=={!mu_small,11'h7ff}"),
         ("phase[RECEIVE] && loaded_bytes<total","phase[RECEIVE] && !count_complete"))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire mu_small,'),
         ("check_address < 21'h100000","!check_address[20] && !(mu_small && check_address[19])"),
         ('nes_rom_loader loader(', 'nes_rom_loader loader(.mu_small(mu_small),'))
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire mu_small,'),
         ("loaded_bytes!=21'h100000","loaded_bytes!={!mu_small,mu_small,19'd0}"),
         ('// This loader accepts exactly256KiB PRG+128KiB CHR-ROM, including its32KiB',
          '// Only the PRG payload counts toward admission on these MMC5 boards.'),
         (' // mirror mode. A future CHR-RAM loader must change this admission contract.',''))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire mu_small,'),
         ("21'h0fffff","{1'b0,!mu_small,19'h7ffff}"))
    edit(b/'cart_nrom.sv',("{5'd0,prg}", "{5'd0,prg[19]&prg_mask[19],prg[18:0]}"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire mu_small,'),
         ("cpumem_addr<25'h100000","cpumem_addr<25'h100000 && !(mu_small && cpumem_addr[19])"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m5s\0"',r'"m5u\0"'),(r'"m5\0"',r'"m5u\0"'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=(nes_board_id==0x84 || nes_board_id==0xb5) ? 0xcd : '))
        edit(s/'nes_mmc479.h',('nes_board_id==0x7f||','nes_board_id==0xb5||nes_board_id==0x7f||'),
             ('nes_board_id==0x7e||','nes_board_id==0x84||nes_board_id==0x7e||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1337')
                    data=data.replace(prefix+b'1337',prefix+b'1338')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
