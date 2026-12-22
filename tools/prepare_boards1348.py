# SPDX-License-Identifier: MIT
"""Bind mapper 192 and both mapper 195 sizes to the same 4 KiB CHR RAM."""
from typing import NamedTuple
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit

OUT=PROBES/'nes-window1348'
PRIOR=PROBES/'nes-window1347'
BASE=PRIOR/'arm01'
M192=PROBES/'nes-cart1092/route-192/inputs'
M195=PROBES/'nes-window1317/trial06/fit/inputs'
TREE='mx195u'
NAME='nes-mxr.bi3'


class Profile(NamedTuple):
    board_id: int
    prg_bits: int
    chr_bits: int
    ram_first_bank: int
    state_words: int

    @property
    def geometry(self):
        return 64 | (4 if self.chr_bits==17 else 0) | self.ram_first_bank


FAMILY=0xd5
MODES={
    '192':    Profile(0x88,19,18,8,2146),
    'mx195':  Profile(0x9f,19,18,0,2146),
    'mx195s': Profile(0xa0,19,17,0,2146),
}
PAGE,LARGE,SMALL=MODES.values()


def board(dst):
    # Bits 3 and 2 select the RAM page and the physical A17 mirror.
    # 192 with the small mirror is reserved. Never derive a mode from a title.
    assert [p.geometry for p in MODES.values()]==[72,64,68]
    ident=(f"(mx_192 ? 8'h{PAGE.board_id:02x} : mx_small ? 8'h{SMALL.board_id:02x} : "
           f"8'h{LARGE.board_id:02x}) : 8'h{FAMILY:02x}")
    b=dst/TREE
    shutil.copytree(M195,b)
    assert (M192/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    edit(b/'nes_rom_spi.sv',
         ('output reg mx_small,','output reg mx_192,mx_small,'),
         ("(mx_small ? 8'ha0 : 8'h9f) : 8'hbc",ident),
         ('mx_small<=0;mx_bound','mx_192<=0;mx_small<=0;mx_bound'),
         ('mx_small<=pending_arg[2];','{mx_192,mx_small}<=pending_arg[3:2];'),
         ("(arg & 8'hfa)!=8'h42","(arg & 8'hf2)!=8'h42 || (&arg[3:2])"))
    edit(b/'nes_spi_boot.sv',('module nes_spi_boot(', 'module nes_spi_boot(output wire mx_192,'),
         ('control(.mx_small','control(.mx_192(mx_192),.mx_small'))
    edit(b/'nes_live_joint.sv',(' nes_probe dut(.*);',""" wire page_mem;
 (* preserve *) reg page_meta,mx_192;
 always @(posedge clk)begin page_meta<=page_mem;mx_192<=page_meta;end
 nes_probe dut(.*);"""),
         ('loader_boot(.source','loader_boot(.mx_192(page_mem),.source'),
         ("ppumem_addr[21:12]==10'h200","ppumem_addr[21:12]=={8'h80,mx_192,1'b0}"),
         ('rom_service(.native','rom_service(.mx_192(mx_192),.native'),
         ('local_memory(.chr','local_memory(.mx_192(mx_192),.chr'),
         ('snapshot(.frame_unchanged','snapshot(.mx_192(mx_192),.frame_unchanged'),
         ('direct_path(.chr_req','direct_path(.mx_192(mx_192),.chr_req'))
    crossing=('-from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|'
              'nes_rom_spi_check:control|mx_192}] -to [cdc181_exact {nes_live_joint:core|page_meta}]')
    with (b/'board.sdc').open('a') as fp:
        fp.write('\nset_max_delay 45.454 '+crossing+'\nset_false_path -hold '+crossing+'\n')
    edit(b/'nes_probe.sv',('module nes_probe(', 'module nes_probe(input wire mx_192,'),
         (".mapper_flags(64'h80c0)",".mapper_flags({62'h2030,{2{!mx_192}}})"))
    edit(b/'cart_nrom.sv',(".flags(32'd195)",".flags({30'd48,flags[1:0]})"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire mx_192,'),
         ("[21:12]==10'h200","[21:12]=={8'h80,mx_192,1'b0}",2))
    edit(b/'nes_checkpoint_memory.sv',('input wire clk, reset, paused,','input wire mx_192,clk, reset, paused,'),
         ("[21:12]==10'h200","[21:12]=={8'h80,mx_192,1'b0}"))
    edit(b/'nes_chr_snapshot.sv',('input wire clk,reset,changed','input wire mx_192,clk,reset,changed'),
         ('assign reply_addr = BASE | prior;',"""wire [17:0] page_base=mx_192 ? 18'h2000 : BASE;
 assign reply_addr = page_base | prior;"""),('(BASE>>WIDTH)','(page_base>>WIDTH)'))
    edit(b/'nes_direct206.sv',('module nes_direct206(','module nes_direct206(input wire mx_192,'),
         ('source(.chr_req','source(.mx_192(mx_192),.chr_req'))
    edit(b/'nes_source_tile192.sv',('parameter integer EXTERNAL_PLAN=0\n)(', 'parameter integer EXTERNAL_PLAN=0\n)(input wire mx_192,'),
         ("chr_addr[17:12]==6'h0","chr_addr[17:12]=={4'd0,mx_192,1'b0}"))

    # Both legal lengths are aligned to 128 KiB. Compare the three upper
    # address bits and keep the independent full-width response tag.
    for unit,addr in [('nes_rom_boot','check_address'),('nes_rom_spi','check_next')]:
        edit(b/(unit+'.sv'),(addr+(' < ' if unit=='nes_rom_boot' else '<')+"(mx_small ? 20'ha0000 : 20'hc0000)",
               f"(!{addr}[19] || (!{addr}[18] && (!mx_small || !{addr}[17])))"))
    edit(b/'nes_rom_loader.sv',('loaded_bytes<total','!count_complete'),
         ("(low_full && loaded_bytes[19:8]==(mx_small ? 12'h9ff : 12'hbff))",
          "(low_full && (&loaded_bytes[16:8]) && loaded_bytes[19:17]=={2'b10,!mx_small})"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"192\0"',r'"mxr\0"'),(r'"mx195u\0"',r'"mxr\0"',2))
        edit(s/'nes_run136.inc',('unsigned initial=',f'unsigned initial=nes_board_id=={PAGE.board_id:#x} ? {FAMILY:#x} : '),
             *( (f'[{p.board_id:#x}-0x94]=0xbc,',f'[{p.board_id:#x}-0x94]={FAMILY:#x},')
               for p in (LARGE,SMALL)))
        edit(s/'nes_mmc479.h',('nes_board_id==0x96 || nes_board_id==0x9b',f'nes_board_id=={PAGE.board_id:#x} || nes_board_id==0x96 || nes_board_id==0x9b'))
        header=(s/'nes_mmc479.h').read_bytes()
        assert f'nes_board_id=={SMALL.board_id:#x} ? {SMALL.geometry}u : {LARGE.geometry}u'.encode() in header
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1347')
                    data=data.replace(prefix+b'1347',prefix+b'1348')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial)
    else:raise ValueError(sys.argv[2])
