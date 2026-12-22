# SPDX-License-Identifier: MIT
"""One image for 512 KiB AxROM and non-battery 32–256 KiB UxROM."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1340'
PRIOR=PROBES/'nes-window1339'
BASE=PRIOR/'arm01'
AX=PROBES/'nes-cart1092/route-m7/inputs'
UX=PROBES/'nes-cart1134/fit-unh/inputs'
TREE='axu'
NAME='nes-axu.bi3'


def board(dst,*,registered=True,grouped=True,split_count=True,short_decode=True):
    b=dst/TREE
    shutil.copytree(UX,b)
    spi=b/'nes_rom_spi.sv'
    boot=b/'nes_spi_boot.sv'
    live=b/'nes_live_joint.sv'
    edit(spi,("((arg&8'hc2)!=8'h02)", "(arg!=2 && arg!=3)"))
    edit(boot,('control(.ux_config(ux_config),.check_enable','control(.check_enable'))
    edit(live,('loader_boot(.ux_config(ux_config_raw),.source_local_reset207','loader_boot(.source_local_reset207'))
    # 42..7F carry the existing four UxROM option bits, 82/83 mean AxROM.
    bind_geometry(b,'ax','cf','a4','82',selector_only=True)
    edit(spi,("ax_small<=pending_arg[2];","ax_small<=pending_arg[7];"),
         ("(arg & 8'hfa)!=8'h42","((arg & 8'hc2)!=8'h42 && arg[7:1]!=7'h41)"),
         ("ux_config<=pending_arg[5:2]", "if(!ax_bound)ux_config<=pending_arg[5:2]"))
    edit(boot,('control(.ax_small','control(.ux_config(ux_config),.ax_small'),
         ("ux_total=20'h08000 << ux_config[3:2]","ux_total=ax_small ? 20'h80000 : (20'h08000 << ux_config[3:2])"))
    edit(live,('loader_boot(.ax_small','loader_boot(.ux_config(ux_config_raw),.ax_small'),
         ('nes_rom_early rom_service(', 'nes_rom_early rom_service(.ax_small(ax_small),'))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire ax_small,'),
         ("cpumem_addr<25'h40000","!(|cpumem_addr[24:19]) && (ax_small || !cpumem_addr[18])"))
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire ax_small,'),
         ("ux_config,16'h8002","ux_config,(ax_small ? 16'h8007 : 16'h8002)"),
         ("21'h03ffff","{2'b00,ax_small,18'h3ffff}"))
    edit(b/'cart_nrom.sv',
         ('wire direct_write=flags[17];','wire ax=flags[0];\nwire direct_write=ax || flags[17];'),
         ('reg [3:0] page;',"""reg [4:0] page;
wire [4:0] mask=ax ? 5'h1f : {1'b0,page_mask};
wire [4:0] bank=ax ? {page[3:0],prg_ain[14]} : {1'b0,prg_ain[14] ? page_mask : page[3:0]};"""),
         ('[3:0]&page_mask','[4:0]&mask',2),
         ("{60'd0,page}","{59'd0,page}"),
         ("{7'd0,(prg_ain[14] ? page_mask : page),","{6'd0,bank,"),
         ('assign vram_a10=flags[16]', 'assign vram_a10=ax ? page[4] : flags[16]'))
    edit(b/'nes_rom_loader.sv',('phase[RECEIVE] && loaded_bytes<total','phase[RECEIVE] && !count_complete'))

    if split_count:
        # With count_update enabled and increment false, only reset, STOP
        # and BEGIN remain. Do not duplicate admission in the data mux.
        edit(b/'nes_rom_loader.sv',
             ('count_begin && load_chr32 && !active_reset','!stop && load_chr32 && !active_reset',2))
    if short_decode:
        # Supported PRG lengths are multiples of 32 KiB. Low address bits
        # cannot change the result, including the final byte and exact end.
        edit(b/'nes_rom_boot.sv',('check_address < ux_total','check_address[19:15] < ux_total[19:15]'))
        edit(b/'nes_rom_loader.sv',
             ("""wire to_run=!fault && ((phase[READY] && !ir_command_bad && !stop && !accepted_load_begin && accepted_start) ||
  (phase[RUN] && !accepted_load_begin && !accepted_start && !accepted_load_end && !stop && !accepted_load_valid));""",
              """wire to_run=!fault && !stop && (
  (phase[READY] && !commands_blocked && start && !(load_begin || load_valid || load_end)) ||
  (phase[RUN] && (commands_blocked || !(load_begin || load_valid || load_end || start))));"""))
    # E8..EB occupy one aligned group. The MISO selector needs no subcommand bits.
    if grouped:
        edit(b/'nes_plan_spi200.sv',
             ("wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
              "wire ours=command[7:2]==6'b111010;"))
    # Register terminal count at the preceding BEGIN. Same saturation,
    # including consecutive BEGINs, without 32-bit feedback on serial CE.
    if registered:
        edit(b/'nes_source_epoch207.sv',
             ('reg exhausted;', 'reg exhausted,at_max;'),
             ('serial<=0;exhausted<=0;', 'serial<=0;exhausted<=0;at_max<=0;'),
             ("if(serial==32'hffffffff)", "if(at_max)"),
             ("serial<=next_serial;", "serial<=next_serial;at_max<=(serial==32'hfffffffe);"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m7\0"',r'"axu\0"'),(r'"unh\0"',r'"axu\0"'),
             (' : (shape<<4)|(nes_nr_vertical<<2)', ' : 64u|(shape<<4)|(nes_nr_vertical<<2)'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=(nes_board_id==0x82 || nes_board_id==0xa4) ? 0xcf : '))
        edit(s/'nes_mmc479.h',('NES_BEGIN_SIZE (nes_board_id==0xad', 'NES_BEGIN_SIZE (nes_board_id==0x82 ? 128u : nes_board_id==0xad'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1339')
                    data=data.replace(prefix+b'1339',prefix+b'1340')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':
        board(trial,registered=trial.name!='trial01',
              grouped=trial.name not in ('trial01','trial02'),
              split_count=trial.name not in ('trial01','trial02','trial03'),
              short_decode=trial.name not in ('trial01','trial02','trial03','trial04'))
    else:raise ValueError(sys.argv[2])
