# SPDX-License-Identifier: MIT
"""Bind AxROM 256 and UxROM 256/512 once, with separate legacy save IDs."""
import shutil
import sys
from prepare_boards1311 import PROBES, REPO, edit

OUT=PROBES/'nes-window1328'
PRIOR=PROBES/'nes-window1327'
BASE=PRIOR/'arm01'
SMALL=PRIOR/'trial02/fit/inputs'
LARGE=PROBES/'nes-cart1145/fit-ux512/inputs'
TREE='au'
NAME='nes-au.bi3'


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"au256\0"',r'"au\0"',2),(r'"ux512\0"',r'"au\0"'))
        edit(s/'nes_run136.inc',('nes_board_id==0x9d)?0xc3','nes_board_id==0x9d||nes_board_id==0xad)?0xc4'))
        # AD is NES 2.0 submapper 2 only. It always uses ROM bus conflicts.
        edit(s/'nes_mmc479.h',('#define NES_BEGIN_SIZE (nes_board_id==0xb1',
                               '#define NES_BEGIN_SIZE (nes_board_id==0xad ? 80u : nes_board_id==0xb1'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1327')
                    data=data.replace(prefix+b'1327',prefix+b'1328')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


def board(dst, *, constrain=True):
    b=dst/TREE
    shutil.copytree(SMALL,b)
    if constrain:
        # Like ux_direct, only the first of the two preserved CDC flops
        # samples asynchronous data. The size is locked before ROM load.
        # Keep timing on the second stage and all consumer paths.
        sdc=b/'board.sdc'
        edges=[s for s in sdc.read_text().splitlines() if '|ux_meta}' in s]
        assert len(edges)==2 and edges[0].startswith('set_max_delay 11.904 ')
        assert edges[1].startswith('set_false_path -hold ')
        with sdc.open('ab') as f:
            for edge in edges:
                f.write(('\n'+edge.replace('|ux_meta}', '|wide_meta}').replace('|ux_direct}', '|wide_prg}')+'\n').encode())
    edit(b/'nes_rom_spi.sv',
         ('output reg ax_small,','output reg wide_prg,ax_small,'),
         ("8'hb0 : 8'h9d) : 8'hc3","8'hb0 : wide_prg ? 8'had : 8'h9d) : 8'hc4"),
         ('ax_small<=0;ax_bound','wide_prg<=0;ax_small<=0;ax_bound'),
         ('ax_small<=pending_arg[2];','{wide_prg,ax_small}<={pending_arg[4],pending_arg[2]};'),
         ("(arg & 8'hf2)!=8'h42","(arg & 8'he2)!=8'h42 || (arg[4] && arg[2])"))
    edit(b/'nes_spi_boot.sv',
         ('output wire ax_small,','output wire wide_prg,ax_small,'),
         ('control(.ux_direct','control(.wide_prg(wide_prg),.ux_direct'),
         ('boot(.check_enable','boot(.wide_prg(wide_prg),.check_enable'),
         ('content_lifetime(.mem_clk','content_lifetime(.wide_prg(wide_prg),.mem_clk'))
    edit(b/'nes_rom_loader.sv',
         ('input wire load_begin,','input wire wide_prg,load_begin,'),
         ("total=20'h40000","total=wide_prg ? 20'h80000 : 20'h40000"),
         ("loaded_bytes[19:8]==12'h3ff","loaded_bytes[19:8]=={1'b0,wide_prg,10'h3ff}"))
    edit(b/'nes_rom_boot.sv',
         ('module nes_rom_boot(', 'module nes_rom_boot(input wire wide_prg,'),
         ("check_address < 20'h40000","!check_address[19] && (wide_prg || !check_address[18])"),
         ('loader(.check_loaded','loader(.wide_prg(wide_prg),.check_loaded'))
    edit(b/'nes_source_epoch207.sv',
         ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire wide_prg,'),
         ("loaded_bytes!=20'h40000","loaded_bytes!=(wide_prg ? 20'h80000 : 20'h40000)"))
    edit(b/'nes_live_joint.sv',
         ('wire ax_mem;',"""wire ax_mem,wide_mem;
 (* preserve *) reg wide_meta,wide_prg;
 always @(posedge clk)begin wide_meta<=wide_mem;wide_prg<=wide_meta;end"""),
         ('loader_boot(.ux_direct','loader_boot(.wide_prg(wide_mem),.ux_direct'),
         ('rom_service(.native_core_safe','rom_service(.wide_prg(wide_prg),.native_core_safe'))
    edit(b/'nes_rom_service.sv',
         ('module nes_rom_early(', 'module nes_rom_early(input wire wide_prg,'),
         ("cpumem_addr<25'h40000","!(|cpumem_addr[24:19]) && (wide_prg || !cpumem_addr[18])"))
    edit(b/'nes_probe.sv',('input wire ax_small,ux_direct','input wire wide_prg,ax_small,ux_direct'),
         ("21'h03ffff","{2'b00,wide_prg,18'h3ffff}"))
    edit(b/'cart_nrom.sv',
         ('reg [3:0] page;',"""reg [4:0] page;
wire wide=prg_mask[18];"""),
         ("wire [3:0] bank=ax ? {page[2:0],prg_ain[14]} : (prg_ain[14] ? 4'hf : page);",
          """wire [4:0] mask={ax | wide,!ax,3'b111};
wire [4:0] bank=ax ? {1'b0,page[2:0],prg_ain[14]} : (prg_ain[14] ? {wide,4'hf} : page);"""),
         ('{ax ? SaveStateBus_Din[4] : SaveStateBus_Din[3],SaveStateBus_Din[2:0]}','SaveStateBus_Din[4:0] & mask'),
         ('{ax ? prg_din[4] : prg_din[3],prg_din[2:0]}','prg_din[4:0] & mask'),
         ("{59'd0,ax & page[3],~ax & page[3],page[2:0]}","{59'd0,page}"),
         ("{7'd0,bank,","{6'd0,bank,"),
         ('ax ? page[3] : chr_ain_orig','ax ? page[4] : chr_ain_orig'))


if __name__=='__main__':
    {'board':board,'arm':arm,'initial':lambda dst:board(dst,constrain=False)}[sys.argv[2]](OUT/sys.argv[1])
