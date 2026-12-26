# SPDX-License-Identifier: MIT
"""Expand MXR in place. BEGIN bit 4 selects short PRG on 195 or vertical reset on 192."""
import sys,shutil
from play_cart1413 import OUT,edit
from prepare_fps1404 import RTL,TREE

def prepare(dest):
    b=dest/'mxr'
    shutil.copytree(RTL/TREE,b)
    length="(mx_short ? 20'h80000 : mx_small ? 20'ha0000 : 20'hc0000)"
    edit(b/'nes_rom_spi.sv',
        ('output reg mx_192,mx_small,','output reg mx_192,mx_small,mx_short,mx_v,'),
        ('if(reset)begin mx_192<=0;', 'if(reset)begin mx_short<=0;mx_v<=0;mx_192<=0;'),
        ('{mx_192,mx_small}<=pending_arg[3:2];', '''begin
       {mx_192,mx_small}<=pending_arg[3:2];
       mx_short<=pending_arg[4] && !pending_arg[3];
       mx_v<=pending_arg[4] && pending_arg[3];
     end'''),
        ("(arg & 8'hf2)!=8'h42 || (&arg[3:2])", "(arg & 8'he2)!=8'h42 || (arg[2] && (arg[3] || arg[4]))"),
        ('(!check_next[18] && (!mx_small','(!mx_short && !check_next[18] && (!mx_small'),
        ("(mx_small ? 20'ha0000 : 20'hc0000)",length))
    edit(b/'nes_spi_boot.sv',('output wire mx_192,','output wire mx_192,mx_v,'),('wire mx_small;', 'wire mx_small,mx_short;'),
         ('control(.mx_192(mx_192),','control(.mx_v(mx_v),.mx_192(mx_192),'),
         ('.mx_small(mx_small),','.mx_short(mx_short),.mx_small(mx_small),',3))
    edit(b/'nes_source_epoch207.sv',('input wire mx_small,','input wire mx_short,mx_small,'),
         ("(mx_small ? 20'ha0000 : 20'hc0000)",length))
    edit(b/'nes_rom_boot.sv',('input wire mx_small,','input wire mx_short,mx_small,'),
         ('.mx_small(mx_small),','.mx_short(mx_short),.mx_small(mx_small),',2),
         ('(!check_address[18] && (!mx_small','(!mx_short && !check_address[18] && (!mx_small'),
         ("assign check_response_address={raw_check_address[21],raw_check_address[18:0]};",
          """assign check_response_address=mx_short ?
     {1'b0,raw_check_address[21],raw_check_address[17:0]} :
     {raw_check_address[21],raw_check_address[18:0]};"""),
         ('physical_check_address=check_address[19] ?',"""physical_check_address=mx_short ?
       {check_address[18],3'd0,check_address[17:0]} : check_address[19] ?"""))
    edit(b/'nes_rom_loader.sv',('input wire mx_small,','input wire mx_short,mx_small,'),
         ("(mx_small ? 20'ha0000 : 20'hc0000)",length),
         ("byte_address=loaded_bytes[19]?22'h200000+{3'd0,loaded_bytes[18:0]}:{2'd0,loaded_bytes};",
          """byte_address=mx_short ? {loaded_bytes[18],3'd0,loaded_bytes[17:0]} :
     loaded_bytes[19]?22'h200000+{3'd0,loaded_bytes[18:0]}:{2'd0,loaded_bytes};"""),
         ('loaded_bytes[19]?byte_address','byte_address[21]?byte_address',3),
         ("loaded_bytes[19:17]=={2'b10,!mx_small}", "loaded_bytes[19:17]==(mx_short ? 3'b011 : {2'b10,!mx_small})"))
    # All 32 PRG banks wrap onto the 256 KiB span, including both fixed banks.
    edit(b/'nes_rom_physical.sv',('input wire mx_small,','input wire mx_short,mx_small,'),
         ('selected_address[21:18],selected_address[17]', 'selected_address[21:19],selected_address[18] & ~mx_short,selected_address[17]'))
    edit(b/'nes_live_joint.sv',('wire page_mem;','wire page_mem,vertical_mem;'),
         ('reg page_meta,mx_192;', 'reg page_meta,mx_192,vertical_meta,mx_v;'),
         ('page_meta<=page_mem;', 'vertical_meta<=vertical_mem;mx_v<=vertical_meta;page_meta<=page_mem;'),
         ('loader_boot(.mx_192(page_mem),','loader_boot(.mx_v(vertical_mem),.mx_192(page_mem),'))
    edit(b/'nes_probe.sv',('input wire mx_192,','input wire mx_v,mx_192,'),
         ("{62'h2030,{2{!mx_192}}}","{49'd1,mx_v,12'h030,{2{!mx_192}}}"))
    edit(b/'cart_nrom.sv',(".flags({30'd48,flags[1:0]})", ".flags({17'd0,flags[14],12'd48,flags[1:0]})"))
    f=b/'board.sdc'
    lines=[l.replace('page_meta','vertical_meta').replace('|mx_192}', '|mx_v}') for l in f.read_text().splitlines() if '|page_meta}' in l]
    assert len(lines)==2
    with f.open('ab') as h:h.write(('\n'+'\n'.join(lines)+'\n').encode())

    from arm_cart1413 import loader_codes
    loader_codes(b)

if __name__=='__main__':prepare(OUT/sys.argv[1])
