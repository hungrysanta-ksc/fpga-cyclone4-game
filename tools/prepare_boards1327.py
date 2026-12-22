# SPDX-License-Identifier: MIT
"""Share the 256 KiB AxROM and vertical UxROM latch, preserving both slot layouts."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1327'
PRIOR=PROBES/'nes-window1325'
BASE=PRIOR/'arm01'
AX=PROBES/'nes-cart1147/fit-ax256/inputs'
UX=PROBES/'nes-cart1129/guard-uorb/inputs'
TREE='au256'
NAME='nes-au256.bi3'


def board(dst,compact=True):
    b=dst/TREE
    shutil.copytree(UX,b)
    if compact:
        # Only the upper six bits decide ownership of E8..EB. Keep the two
        # subcommand bits out of both combinational output-enable cones.
        edit(b/'nes_plan_spi200.sv',
             ("wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
              "(* keep *) wire ours=command[7:2]==6'b111010;"))
    # Normalize the direct-write variant for the common one-shot BEGIN binder.
    spi=b/'nes_rom_spi.sv'
    boot=b/'nes_spi_boot.sv'
    live=b/'nes_live_joint.sv'
    edit(spi,("((arg&8'hf6)!=8'h02)", "(arg!=2 && arg!=3)"))
    edit(boot,('control(.ux_direct(ux_direct),.check_enable','control(.check_enable'))
    edit(live,('loader_boot(.ux_direct(ux_direct_raw),.source_local_reset207','loader_boot(.source_local_reset207'))
    bind_geometry(b,'ax','c3','9d','b0',selector_only=True)
    edit(spi,("(arg & 8'hfa)", "(arg & 8'hf2)"))
    edit(boot,('control(.ax_small','control(.ux_direct(ux_direct),.ax_small'))
    edit(live,('loader_boot(.ax_small','loader_boot(.ux_direct(ux_direct_raw),.ax_small'))
    edit(b/'nes_probe.sv',('input wire ux_direct,','input wire ax_small,ux_direct,'),
         ("ux_direct,17'h0c002","ux_direct,(ax_small ? 17'h08007 : 17'h0c002)"))
    edit(b/'cart_nrom.sv',
         ('reg [3:0] page;', ''),
         ('// Four-bit UxROM latch. The upper 16 KiB always selects the last page.',
          """// Mapper 7 stores CIRAM A10 in latch bit 4. Mapper 2 stores PRG A17 in bit 3.
reg [3:0] page;
wire ax=flags[0];
wire [3:0] bank=ax ? {page[2:0],prg_ain[14]} : (prg_ain[14] ? 4'hf : page);"""),
         ('page<=SaveStateBus_Din[3:0];',
          'page<={ax ? SaveStateBus_Din[4] : SaveStateBus_Din[3],SaveStateBus_Din[2:0]};'),
         ('page<=prg_din[3:0];','page<={ax ? prg_din[4] : prg_din[3],prg_din[2:0]};'),
         ("{60'd0,page}","{59'd0,ax & page[3],~ax & page[3],page[2:0]}"),
         ('wire work_ram=prg_ain','wire work_ram=!ax && prg_ain'),
         ("{7'd0,(prg_ain[14] ? 4'hf : page),","{7'd0,bank,"),
         ('assign vram_a10=chr_ain_orig[10];','assign vram_a10=ax ? page[3] : chr_ain_orig[10];'),
         ("{11'h740,chr_ain_orig[10:0]}","{11'h740,vram_a10,chr_ain_orig[9:0]}"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"ax256\0"',r'"au256\0"'),(r'"uorb\0"',r'"au256\0"'),
             ('id!=0xa4 ? 0 :','id!=0xa4 ? (id==0xb0 ? 68u : 64u) :'))
        edit(s/'nes_run136.inc',('0xc2:nes_board_id','0xc2:(nes_board_id==0xb0||nes_board_id==0x9d)?0xc3:nes_board_id'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1325')
                    data=data.replace(prefix+b'1325',prefix+b'1327')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for step in sys.argv[2:] or ['board']:
        {'board':board,'original_decode':lambda dst:board(dst,False),'arm':arm}[step](OUT/sys.argv[1])
