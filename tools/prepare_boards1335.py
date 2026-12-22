# SPDX-License-Identifier: MIT
"""MMC3 with equal PRG and CHR capacity. Preserve both slot identities."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit

OUT=PROBES/'nes-window1335'
PRIOR=PROBES/'nes-window1334'
BASE=PRIOR/'arm01'
HORIZONTAL=PROBES/'nes-cart1105/fit-m4sh/inputs'
VERTICAL=PROBES/'nes-window1331/trial02/fit/inputs'
TREE='m4eq'
NAME='nes-m4eq.bi3'


def board(dst):
    b=dst/TREE
    shutil.copytree(VERTICAL,b)
    # BEGIN flags [3:2] encode 128V, 64V, 128H. Reject 64H.
    edit(b/'nes_rom_spi.sv',
         # Decode the prefix on bit seven. The last bit still selects the
         # coherent readback snapshot on the original command edge.
         (' reg [55:0] snapshot;', ''' reg [55:0] snapshot;
 reg prefix_6a;
 always @(posedge mem_clk)
   if(!ss_sync[1] && sck_sync[1] && !sck_previous && bit_count==6)
     prefix_6a<={shift[5:0],mosi_sync[1]}==7'h35;'''),
         ("if(incoming==8'h6a)snapshot", "if(prefix_6a && !mosi_sync[1])snapshot"),
         ('output reg tv_small,','output reg tv_horizontal,tv_small,'),
         ("(tv_small ? 8'h89 : 8'h89) : 8'hc6","(tv_horizontal ? 8'h96 : 8'h89) : 8'hca"),
         ('begin tv_small<=0;', 'begin tv_horizontal<=0;tv_small<=0;'),
         ('!tv_bound)tv_small<=pending_arg[2];','!tv_bound){tv_horizontal,tv_small}<=pending_arg[3:2];'),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hf2)!=8'h42 || &arg[3:2]"))
    edit(b/'nes_spi_boot.sv',('output wire tv_small,','output wire tv_horizontal,tv_small,'),
         ('control(.tv_small','control(.tv_horizontal(tv_horizontal),.tv_small'))
    edit(b/'nes_live_joint.sv',
         ('wire tv_mem;', 'wire tv_mem,tv_h_mem;'),
         ('reg tv_meta,tv_small;', 'reg tv_meta,tv_small,tv_h_meta,tv_horizontal;'),
         ('tv_meta<=tv_mem;', 'tv_h_meta<=tv_h_mem;tv_horizontal<=tv_h_meta;tv_meta<=tv_mem;'),
         ('loader_boot(.tv_small','loader_boot(.tv_horizontal(tv_h_mem),.tv_small'))
    # Only reset samples the starting mirroring. Writes to $A000 and slot
    # restores subsequently own the mapper register.
    edit(b/'nes_probe.sv',('input wire tv_small,','input wire tv_horizontal,tv_small,'),
         ("mapper_flags(64'd4)","mapper_flags({49'd0,~tv_horizontal,14'd4})"))
    edit(b/'cart_nrom.sv',("flags(32'd16388)","flags({17'd0,flags[14],14'd4})"))
    # Separate the 168 MHz range check from the physical reader. A revoked
    # grant cannot launch a stale request. Reuse the 1113 single-entry stage.
    edit(b/'nes_rom_boot.sv',
         (' assign check_ready=check_active && raw_check_ready;', ''' reg checked_launch;
 reg [21:0] checked_pins;
 always @(posedge mem_clk or posedge reset)
   if(reset) checked_launch<=0;
   else checked_launch<=check_request && check_ready && address_valid &&
                       !(stop || start || load_begin || load_valid || load_end);
 always @(posedge mem_clk)
   if(check_request)checked_pins<=layout(physical_check_address);
 assign check_ready=check_active && raw_check_ready && !checked_launch;'''),
         ('!raw_check_ready || !address_valid','!raw_check_ready || checked_launch || !address_valid'),
         # READY was checked on admission. Loss of READY outside RUN or a
         # sticky fault already asserts reader_reset asynchronously. Keep
         # explicit grant revocation and STOP on the launch edge.
         ('.check_request(check_request && address_valid && !check_failed)', '.check_request(checked_launch && check_enable && !stop)'),
         ('.check_address(layout(physical_check_address))','.check_address(checked_pins)'))
    sdc=b/'board.sdc'
    constraints=[line for line in sdc.read_text().splitlines() if '|tv_meta}' in line]
    assert len(constraints)==2
    with sdc.open('a') as fp:
        # 17 edges at 168 MHz, minus 74 ns device/board and ~8 ns capture.
        # Also check actual address + capture delay after routing, per corner.
        print('set_max_delay 18.0 -from [all_registers] -to [get_ports {ROM_ADDR*}]',file=fp)
        for line in constraints:
            print(line.replace('|tv_small}', '|tv_horizontal}').replace('|tv_meta}', '|tv_h_meta}'),file=fp)


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m4vt\0"',r'"m4eq\0"'),(r'"m4sh\0"',r'"m4eq\0"'))
        edit(s/'nes_run136.inc',('nes_board_id==0x89 ? 0xc6', '(nes_board_id==0x89 || nes_board_id==0x96) ? 0xca'))
        edit(s/'nes_mmc479.h',('nes_board_id==0x89 ?','nes_board_id==0x96 ? 72u : nes_board_id==0x89 ?'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1334')
                    data=data.replace(prefix+b'1334',prefix+b'1335')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
