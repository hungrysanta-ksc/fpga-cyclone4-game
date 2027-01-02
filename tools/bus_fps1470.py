# SPDX-License-Identifier: MIT
"""Gate the address decode once. Keep progress, STOP and fault at /WR retirement."""
from play_fps1470 import OUT
from prepare_boards1311 import edit
from shutil import copytree
import sys


def prepare(k):
    root=OUT/('bus2' if k=='vrc6' else 'bus')/k
    copytree(OUT/k/'fit/inputs',root)
    f=root/'nes_sink_bus165.sv'
    edit(f,("wire [23:0] address_previous=sample_valid[1]?tag:24'd0;",'wire [23:0] address_previous=tag;'),
           ('wire tr_read=read_sync','wire tr_read=sample_valid[1] && read_sync'),
           ('if(active&&write_sync','if(sample_valid[1]&&active&&write_sync'))
    if k=='vrc6':
        edit(f,(' always @(posedge clk or posedge reset)begin',''' // Decode alongside tag. The live ownership gates stay on the retiring edge.
 reg progress_addr1470;
 always @(posedge clk)progress_addr1470<=address_sync==24'h00601d && data_sync==8'ha5;
 always @(posedge clk or posedge reset)begin'''),
             ('      if(address_previous[3:0]==13&&!stop&&!fault)map_progress<=1;',''),
             ("    if(address_previous==24'h006002)", """    if(progress_addr1470&&!stop&&!fault)map_progress<=1;
    if(address_previous==24'h006002)"""))


def selected():
    root=OUT/'select2/vrc6'
    copytree(OUT/'bus2/vrc6',root)
    f=root/'nes_rom_spi.sv'
    assert 'always @(posedge mem_clk or posedge reset)begin\n  if(reset)begin ours<=0;' in f.read_text()
    edit(f,('assign spi_selected=!reset && !SPI_SS && ours;', '''// The ownership flop itself clears asynchronously on reset.
 assign spi_selected=!SPI_SS && ours;'''))


if __name__=='__main__':
    for k in sys.argv[1:]:
        if k=='select':selected()
        else:prepare(k)
