# SPDX-License-Identifier: MIT
"""Combine mapper 2/7 with existing PRG RAM, save IDs and five CDC bits."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit

OUT=PROBES/'nes-window1344'
PRIOR=PROBES/'nes-window1343'
BASE=PRIOR/'arm03'
AU=PROBES/'nes-window1328/trial02/fit/inputs'
AXU=PROBES/'nes-window1340/trial05/fit/inputs'
TREE='axd'
NAME='nes-axd.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(AXU,b)
    # A4 uses 02..3F. Keep the other boards' existing BEGIN bytes.
    # ax_small is the synchronized fixed-profile bit. In this group, config
    # bit 3 selects 512K AxROM, 2 selects 512K UxROM, 1 direct writes,
    # 0 selects 256K AxROM. The variable group retains its size encoding.
    edit(b/'nes_rom_spi.sv',
         ("(ax_small ? 8'h82 : 8'ha4) : 8'hcf", """(!ax_small ? 8'ha4 : ux_config[3] ? 8'h82 :
   ux_config[2] ? 8'had : ux_config[0] ? 8'hb0 : 8'h9d) : 8'hd2"""),
         ("ax_small<=pending_arg[7];","ax_small<=|pending_arg[7:6];"),
         ("((arg & 8'hc2)!=8'h42 && arg[7:1]!=7'h41)", """!((arg & 8'hc2)==8'h02 || (arg & 8'hf2)==8'h42 ||
               arg[7:1]==7'h29 || arg[7:1]==7'h41)"""),
         ("ux_config<=pending_arg[5:2]^4'b1000;", "ux_config<={pending_arg[7] || ~|pending_arg[6:5],pending_arg[4:2]};"))
    edit(b/'nes_spi_boot.sv',
         ("ux_total=ax_small ? 20'h80000 :", "ux_total=ax_small ? (|ux_config[3:2] ? 20'h80000 : 20'h40000) :"))
    edit(b/'nes_live_joint.sv',('rom_service(.ax_small(ax_small)', 'rom_service(.ax_small(ax_small && |ux_config[3:2])'))
    edit(b/'nes_probe.sv',
         ("{44'd0,ux_config,(ax_small ? 16'h8007 : 16'h8002)}",
          "{43'd0,ax_small,ux_config,((ax_small && (ux_config[3] || ux_config[0])) ? 16'h8007 : 16'h8002)}"),
         ("{2'b00,ax_small,18'h3ffff}","{2'b00,ax_small && |ux_config[3:2],18'h3ffff}"))
    edit(b/'cart_nrom.sv',
         ("wire [3:0] page_mask=4'hf >> ~flags[19:18];","""wire fixed_profile=flags[20];
wire [3:0] page_mask=fixed_profile ? 4'hf : 4'hf >> ~flags[19:18];"""),
         ("wire direct_write=ax || flags[17];","wire direct_write=(ax && prg_mask[18]) || flags[17];"),
         ("wire [4:0] mask=ax ? 5'h1f : {1'b0,page_mask};",
          "wire [4:0] mask=ax ? {1'b1,prg_mask[18],3'b111} : {prg_mask[18],page_mask};"),
         ("{1'b0,prg_ain[14] ? page_mask : page[3:0]};",
          "(prg_ain[14] ? mask : page);"),
         ("assign prg_conflict=", "wire work_ram=fixed_profile && !ax && prg_ain[15:13]==3'b011;\nassign prg_conflict="),
         ("prg_ain[15] ? {6'd0,bank,", "work_ram ? (25'h3c0000 | prg_ain[12:0]) :\n                prg_ain[15] ? {6'd0,bank,"),
         ("assign prg_allow=prg_ain", "assign prg_allow=work_ram || prg_ain"),
         ("page[4] : flags[16]", "page[4] : (fixed_profile || flags[16])"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"axu\0"',r'"axd\0"',2),(r'"au\0"',r'"axd\0"',3),
            (" : 64u|(shape<<4)", " : (shape<<4)"))
        edit(s/'nes_run136.inc',(']=0xc4',']=0xd2',3),(' ? 0xcf :',' ? 0xd2 :'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1343')
                    data=data.replace(prefix+b'1343',prefix+b'1344')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
