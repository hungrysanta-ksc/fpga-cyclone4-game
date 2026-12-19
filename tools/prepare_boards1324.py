# SPDX-License-Identifier: MIT
"""Taito 33/48. Keep both register layouts and the existing IRQ and CIRAM flags."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1324'
PRIOR=PROBES/'nes-window1323'
BASE=PRIOR/'arm02'
SMALL=PROBES/'nes-cart1133/fit-t48/inputs'
LARGE=PROBES/'nes-cart1141/fit-t48x/inputs'
TREE='t48u'
NAME='nes-t48u.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    # Adapt the Taito port ordering to the shared BEGIN decoder.
    spi=b/'nes_rom_spi.sv'
    edit(spi,("((arg&8'hf2)!=8'h02)","(arg!=2 && arg!=3)"))
    edit(b/'nes_spi_boot.sv',('control(.taito_config(taito_config),.check_enable(check_enable),',
         'control(.check_enable(check_enable),.taito_config(taito_config),'))
    edit(b/'nes_live_joint.sv',('loader_boot(.taito_config(taito_raw),.source_local_reset207(reset),',
         'loader_boot(.source_local_reset207(reset),.taito_config(taito_raw),'))
    bind_geometry(b,'tc','c1','a8','a8',shared_save_id=True)
    # Bits 2 and 3 are already used by the mapper and initial mirroring.
    edit(spi,("tc_bound ? (tc_small ? 8'ha8 : 8'ha8)","tc_bound ? 8'ha8"),
         ('tc_small<=pending_arg[2]','tc_small<=pending_arg[4]'),
         ("tc_bound || (arg & 8'hfa)","tc_bound || (arg & 8'he2)"))
    size="(tc_small ? 20'h40000 : 20'h60000)"
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire tc_small,'),
         ("loaded_bytes!=20'h60000","loaded_bytes!="+size))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire tc_small,'),
         ('loader(.check_loaded','loader(.tc_small(tc_small),.check_loaded'),
         ("check_address < 20'h60000","!check_address[19] && !(check_address[18] && (tc_small || check_address[17]))"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire tc_small,load_begin,'),
         ("wire [19:0] total=20'h60000;", "wire [19:0] total="+size+";"),
         ("loaded_bytes<total","!count_complete"),
         ("loaded_bytes==total-1'b1","&loaded_bytes[16:0] && loaded_bytes[18:17]=={!tc_small,tc_small}"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire tc_small,'),
         ("20'h3ffff","{2'b00,!tc_small,17'h1ffff}"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire tc_small,'),
         ("22'h240000", "(tc_small ? 22'h220000 : 22'h240000)",2))
    edit(b/'cart_nrom.sv',
         ('and 256 KiB CHR','and 128/256 KiB CHR'),
         ("wire [63:0] banks={9'b0,", """wire narrow=!chr_mask[17];
wire [63:0] banks=narrow ?
 {15'b0,horizontal,c5[6:0],c4[6:0],c3[6:0],c2[6:0],c1[5:0],c0[5:0],p1,p0} :
 {9'b0,"""),
         ('32:{horizontal,c5,c4,c3,c2,c1,c0,p1,p0}<=SaveStateBus_Din[54:0];',"""32:{horizontal,c5,c4,c3,c2,c1,c0,p1,p0}<=narrow ?
    {SaveStateBus_Din[48],1'b0,SaveStateBus_Din[47:41],1'b0,SaveStateBus_Din[40:34],
     1'b0,SaveStateBus_Din[33:27],1'b0,SaveStateBus_Din[26:20],1'b0,SaveStateBus_Din[19:14],
     1'b0,SaveStateBus_Din[13:8],SaveStateBus_Din[7:0]} : SaveStateBus_Din[54:0];"""),
         ("<=prg_din[6:0];","<=prg_din[6:0] & chr_mask[17:11];",2),
         ("<=prg_din[7:0];","<=prg_din[7:0] & chr_mask[17:10];",4),
         ("4'h8,hint,", "4'h8,hint & chr_mask[17:10],"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"t48\0"',r'"t48u\0"'),
             ('    if(id==0xa8 && nes_cart_bytes==0x60000u)board="t48x";',''))
        edit(s/'nes_mmc479.h',('nes_board_id==0xa8 ? nes_ux_config :',
             'nes_board_id==0xa8 ? (nes_ux_config | (nes_cart_bytes==0x40000u ? 80u : 64u)) :'))
        edit(s/'nes_run136.inc',('0xc0:nes_board_id','0xc0:nes_board_id==0xa8?0xc1:nes_board_id'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1323')
                    data=data.replace(prefix+b'1323',prefix+b'1324')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board']:
        {'board':board,'arm':arm}[step](OUT/sys.argv[1])
