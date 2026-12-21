# SPDX-License-Identifier: MIT
"""Bind four VRC4 configurations once at BEGIN. Slots retain their original IDs."""
from typing import NamedTuple
import shutil,sys
from prepare_boards1311 import PROBES,REPO,edit
from play_boards1349 import OUT,SMALL,LARGE

PRIOR=PROBES/'nes-window1348'
BASE=PRIOR/'arm01'
TREE='v4r'
NAME='nes-v4r.bi3'
FAMILY=0xd6


class Mode(NamedTuple):
    identity:int
    bits:int
    a0:int
    a1:int
    words:int=2658

    @property
    def geometry(self):
        return 64 | ((self.bits==17)<<3) | ((self.a0==2)<<2)


MODES={'vrc4d':Mode(0xa2,18,3,2),'v23l':Mode(0xb2,18,2,3),
       'vrc4b':Mode(0xb3,17,1,0),'v23s':Mode(0xb1,17,2,3)}


def board(dst):
    b=dst/TREE
    shutil.copytree(LARGE,b)
    assert (SMALL/'sink-program.hex').read_bytes()==(b/'sink-program.hex').read_bytes()
    for f in ('nes_native_frame201.sv','nes_native_raster181.sv','nes_patch_capture181.sv'):
        shutil.copyfile(SMALL/f,b/f)
    d,e,t,u=MODES.values()
    assert [p.geometry for p in MODES.values()]==[64,68,72,76]
    ids=f"(vrc_narrow ? (vrc_small ? 8'h{u.identity:x} : 8'h{t.identity:x}) : (vrc_small ? 8'h{e.identity:x} : 8'h{d.identity:x})) : 8'h{FAMILY:x}"
    # vrc_small was the VRC4e wiring flag in both originals. Keep it independent of capacity.
    edit(b/'nes_rom_spi.sv',
         ('output reg vrc_small,','output reg vrc_narrow,vrc_small,'),
         ("(vrc_small ? 8'hb2 : 8'ha2) : 8'hc7",ids),
         ('vrc_small<=0;vrc_bound','vrc_narrow<=0;vrc_small<=0;vrc_bound'),
         ('vrc_small<=pending_arg[2];','{vrc_narrow,vrc_small}<=pending_arg[3:2];'),
         ("(arg & 8'hfa)","(arg & 8'hf2)"),
         ('check_next<loaded_bytes','!check_next[19] && !(vrc_narrow && check_next[18])'),
         ('check_next==loaded_bytes',"check_next=={!vrc_narrow,vrc_narrow,18'd0}"))
    edit(b/'nes_spi_boot.sv',('output wire vrc_small,','output wire vrc_narrow,vrc_small,'),
         ('control(.vrc_small','control(.vrc_narrow(vrc_narrow),.vrc_small'),
         ('boot(.check_enable','boot(.vrc_narrow(vrc_narrow),.check_enable'),
         ('content_lifetime(.mem_clk','content_lifetime(.vrc_narrow(vrc_narrow),.mem_clk'))
    edit(b/'nes_live_joint.sv',('wire vrc_mem;', 'wire vrc_mem,width_mem;'),
         ('reg vrc_meta,vrc_small;', 'reg vrc_meta,vrc_small,width_meta,vrc_narrow;'),
         ('vrc_small<=vrc_meta;', 'vrc_small<=vrc_meta;width_meta<=width_mem;vrc_narrow<=width_meta;'),
         ('loader_boot(.vrc_small','loader_boot(.vrc_narrow(width_mem),.vrc_small'),
         ('rom_service(.chr_plane1','rom_service(.vrc_narrow(vrc_narrow),.chr_plane1'))
    sdc=b/'board.sdc'
    lines=[s.replace('vrc_small','vrc_narrow').replace('vrc_meta','width_meta') for s in sdc.read_text().splitlines() if '|vrc_small}' in s]
    assert len(lines)==2
    with sdc.open('a') as fp:fp.write('\n'+'\n'.join(lines)+'\n')
    edit(b/'nes_probe.sv',('input wire vrc_small,','input wire vrc_narrow,vrc_small,'),
         ("49'd0,vrc_small","48'd0,vrc_narrow,vrc_small"),
         ("21'h03ffff","{3'd0,!vrc_narrow,17'h1ffff}"),("20'h3ffff","{2'd0,!vrc_narrow,17'h1ffff}"))
    edit(b/'cart_nrom.sv',('.vrc4e(flags[14])','.narrow(flags[15]),.vrc4e(flags[14])'),
         ('input wire vrc4e,','input wire narrow,vrc4e,'),
         ('wire a0=vrc4e ? cpu[2] : cpu[3], a1=vrc4e ? cpu[3] : cpu[2];',
          f'wire a0=vrc4e ? cpu[{e.a0}] : narrow ? cpu[{t.a0}] : cpu[{d.a0}], a1=vrc4e ? cpu[{e.a1}] : narrow ? cpu[{t.a1}] : cpu[{d.a1}];'),
         ("2'd0,bank,cpu","2'd0,bank[4] && !narrow,bank[3:0],cpu"),
         ('{patterns[ppu[12:10]],ppu','{patterns[ppu[12:10]] & {~narrow,7\'h7f},ppu'),
         ('{predicted,lookahead',"{predicted & {~narrow,7'h7f},lookahead"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire vrc_narrow,'),
         ("cpumem_addr<25'h40000","cpumem_addr<25'h40000 && !(vrc_narrow && cpumem_addr[17])"),
         ("ppumem_addr<22'h240000","ppumem_addr<22'h240000 && !(vrc_narrow && ppumem_addr[17])"),
         ("ppu_prefetch_address<22'h240000","ppu_prefetch_address<22'h240000 && !(vrc_narrow && ppu_prefetch_address[17])"))
    total="{!vrc_narrow,vrc_narrow,18'd0}"
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire vrc_narrow,'),
         ("loaded_bytes!=20'h80000","loaded_bytes!="+total))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire vrc_narrow,'),
         ('loader(.check_loaded','loader(.vrc_narrow(vrc_narrow),.check_loaded'),
         ("check_address < 20'h80000","!check_address[19] && !(vrc_narrow && check_address[18])"),
         ('check_address[18] ?', '(vrc_narrow ? check_address[17] : check_address[18]) ?'),
         ('| check_address[17:0]',"| {check_address[17] && !vrc_narrow,check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h40000 : 20'd0) | raw_check_address[17:0]",
          "{1'b0,raw_check_address[21] && !vrc_narrow,vrc_narrow ? raw_check_address[21] : raw_check_address[17],raw_check_address[16:0]}"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire vrc_narrow,load_begin,'),
         ("total=20'h80000;",'total='+total+';'),
         ('loaded_bytes<total','!count_complete'),
         ("wire [21:0] byte_address=loaded_bytes[18]?22'h200000+{4'd0,loaded_bytes[17:0]}:{2'd0,loaded_bytes};",
          """wire chr_region=vrc_narrow ? loaded_bytes[17] : loaded_bytes[18];
 wire [21:0] byte_address={chr_region,3'b000,loaded_bytes[17] && !vrc_narrow,loaded_bytes[16:0]};"""),
         ('loaded_bytes[18]?byte_address','chr_region?byte_address',3),
         ("loaded_bytes==total-1'b1","(&loaded_bytes[17:0]) && (loaded_bytes[18]!=vrc_narrow)"))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"v4u\0"',r'"v4r\0"',2),(r'"v4l\0"',r'"v4r\0"',2))
        edit(s/'nes_run136.inc',*((f'[{m.identity:#x}-0x94]='+('0xc2' if m.bits==17 else '0xc7'),
             f'[{m.identity:#x}-0x94]={FAMILY:#x}') for m in MODES.values()))
        edit(s/'nes_mmc479.h',('||nes_board_id==0xb1',''),('||nes_board_id==0xb3',''),
             ('(nes_board_id==0x88 ||',f'nes_board_id==0xb1 ? {MODES["v23s"].geometry}u : (nes_board_id==0xb3 || nes_board_id==0x88 ||'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1348')
                    data=data.replace(prefix+b'1348',prefix+b'1349')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    {'board':board,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
