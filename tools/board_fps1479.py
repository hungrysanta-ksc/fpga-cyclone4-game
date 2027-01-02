# SPDX-License-Identifier: MIT
"""Share V47's two scratch rows and checked exposed column. Keep each
MMC3 collector's native patch, object and display-mask handling."""
from board_fps1475 import inherited, OUT as V47
from prepare_boards1311 import edit
from unittest.mock import patch
from shutil import copytree
import board_fps1473 as common
OUT=V47.parent/'nes-window1479'
K=('mn4','m36')


def prepare(k):
    root=OUT/'active'/k
    copytree(inherited(k),root)
    edit(root/'nes_native_frame201.sv',
         ('nes_native_compact181 compact(','''wire [4:0] walk;wire [5:0] exposed;
 nes_native_compact181 compact(.scroll_pixel(fine_x),.prefetch(ppu_ce && dot==321),
  .x_coarse(scroll_v[4:0]),.walk(walk),.exposed(exposed),'''),
         ('nes_native_raster181 raster(','nes_native_raster181 raster(.walk(walk),.exposed(exposed),'))
    edit(root/'nes_native_raster181.sv',
         ('module nes_native_raster181(', 'module nes_native_raster181(input wire [4:0] walk,input wire [5:0] exposed,'),
         ('line_fine,line_t,line_v};', "line_fine,4'd0,exposed,walk,line_v};"))
    p=root/'nes_native_compact181.sv'
    src=(V47/'active/v47'/p.name).read_text()
    dst=p.read_text()
    def take(left,right):
        a=src.index(left)
        return src[a:src.index(right,a)]
    dst=dst.replace('input wire [5:0] next_rank,','input wire [5:0] next_rank,'+take(' input wire [2:0] scroll_pixel',' input wire clk,'))
    dst=dst.replace(" localparam [10:0] SCRATCH=11'd1088;",take(' reg bank;', ' reg [5:0] column,'))
    start=dst.index(' wire changed=')
    dst=dst[:start]+take(' assign changed=', ' wire [5:0] selected_group')+dst[dst.index(' wire [',start):]
    if k=='mn4':
        dst=dst.replace(' wire [4:0] selected_group=', ' wire map_full=changed && group_count[5];\n wire [4:0] selected_group=')
    if k=='m36':
        dst=dst.replace('assign row_needs_patch=row_bad', 'assign row_needs_patch=(group_count[5] && changed && !empty_row) || row_bad')
    pos=dst.index(' always @(posedge clk) if(!reset && !release_scene && commit_row')
    dst=dst[:pos]+take(' wire [4:0] aligned_x=', ' always @(posedge clk) if(!reset && !release_scene && commit_row')+dst[pos:]
    assert dst.count('SCRATCH')==2
    dst=dst.replace('SCRATCH+column',"{4'b1001,bank,column}").replace('SCRATCH+next_column','lookup')
    dst=dst.replace('different<=different || previous_value!=cell_value;',take('different<=different || (previous_value', '      end'))
    assert dst.count('assign walk=')==1 and dst.count('output wire [4:0] walk')==1
    p.write_bytes(dst.encode())
    with patch.object(common,'OUT',OUT):common.shared(k)


def serial():
    # MN4 provides zero-filled history and pad pages. Reuse the
    # serialized SPI snapshot with delayed pad-page MSB from VRC6.
    class Paths:
        def __truediv__(self,name):
            return OUT/name.replace('/vrc6','/mn4')
    with patch.object(common,'OUT',Paths()):
        common.shift()
        common.hold()


def offset():
    root=OUT/'offset/mn4'
    copytree(OUT/'hold/mn4',root)
    # All three offset consumers compare to zero-extended 20-bit
    # values. Keep the high nibble's nonzero predicate, never truncate.
    edit(root/'nes_rom_spi.sv',
        (' reg [23:0] offset;', ''' reg [20:0] offset;
 reg [2:0] offset_write;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)offset_write<=0;
  else if(ss_sync[1])offset_write<=0;
  else if(sck_sync[1] && !sck_previous)
    offset_write<=bit_count==6 ? {byte_count==1,byte_count==2,byte_count==3} : 3'b0;
 end'''),
        ("offset=={4'd0,check_next}", "offset=={1'b0,check_next}"),
        ("offset[23:12]!={4'd0,loaded_bytes[19:12]}", "offset[20:12]!={1'b0,loaded_bytes[19:12]}"),
        ('      1:offset[23:16]<=incoming;2:offset[15:8]<=incoming;3:offset[7:0]<=incoming;', ''),
        ("    if(byte_last)begin", '''    if(offset_write[2])offset[20:16]<={|incoming[7:4],incoming[3:0]};
    if(offset_write[1])offset[15:8]<=incoming;
    if(offset_write[0])offset[7:0]<=incoming;
    if(byte_last)begin'''))


def ready():
    root=OUT/'ready/mn4'
    copytree(OUT/'offset/mn4',root)
    # Like RUN, READY cannot coexist with reset. Retain the sticky
    # fault gate, PSRAM pin gates and raw reader cancellation.
    loader=root/'nes_rom_loader.sv'
    text=loader.read_text()
    assert "if(reset)phase<=16'b1;" in text and "else if(active_reset)phase<=16'b1;" in text
    edit(loader,('assign check_loaded=!active_reset && !fault && phase[READY];',
                 'assign check_loaded=!fault && phase[READY];'))


if __name__=='__main__':
    for k in K:prepare(k)
    serial()
    offset()
    ready()
