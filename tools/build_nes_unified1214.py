# SPDX-License-Identifier: MIT
"""1214. Single output pointer and on-write CRC for ordinary and map bytes."""
import sys
from pathlib import Path
from build_nes_compact1213 import literal_only,replace,build

def unified(board):
    literal_only(board)
    codec=board/"nes_geometry_sender653.sv"
    spi=board/"nes_native_spi165.sv"

    def span(src,a,b):
        s=src.read_text()
        start=s.index(a)
        return s[start:s.index(b,start)]

    replace(codec,[
        (span(codec,"module nes_geometry_sender653"," localparam INIT"),"""module nes_geometry_sender653(
 input wire clk,reset,run,input wire [6:0] cells,input wire [12:0] base,
 input wire [15:0] generation,input wire [7:0] q,input wire [15:0] crc,
 output reg [8:0] address,output reg write_en,output reg [7:0] write_data,output wire done
);
"""),
        ("INIT=0,CRC_SCAN=1,HEADER","INIT=0,HEADER"),
        ("reg [7:0] outpos,first;","reg [7:0] first;"),
        (span(codec," wire [6:0] distance"," always @* begin"),""" // The same byte cursor visits the candidate, reference and literal.
 // Reference is 2*d bytes back. The return edge also advances one byte.
 wire [7:0] back=lane==0?2:lane==1?4:lane==2?8:66;
 wire [7:0] delta=state==CMP_A ? -back : state==CMP_B ? back+8'd1 : 8'd1;
 wire [7:0] advanced=address[7:0]+delta;
 wire [6:0] next_cell=index+(state==COMMAND ? best : 6'd1);
 wire committing=best>=2 || index==cells;
 assign done=state==FINISHED;
"""),
        (span(codec,"   if(INGRESS_CRC","    HEADER:if(index==9)"),"""  end else if(wait_read)wait_read<=0;
  else begin
   case(state)
    INIT:begin index<=0;literal_start<=0;state<=HEADER;end
"""),
        ("distance>index","back[7:1]>index"),
        ("else index<=index+1'b1;","else index<=next_cell;"),
        ("!committing)begin index<=index+1'b1;","!committing)begin index<=next_cell;"),
        ("if(index==cells)begin crc<=16'hffff;fetch(9'd0,CRC_SCAN);end","if(index==cells)state<=FINISHED;")
    ])
    replace(spi,[
        (span(spi," reg has_header;"," wire [7:0] spi_index"),""" reg has_header;
 wire transform=sealed && cells!=0;
 wire done652,wen652;wire [8:0] addr652;wire [7:0] wd652;
 wire active=transform && !done652;
 wire available=sealed && !active;
 wire compact=transform && done652;
 wire [8:0] public_size=used;
 wire [15:0] public_crc=block_crc;
"""),
        (span(spi," wire [15:0] crc_arg"," wire cell_write="),""" reg [15:0] map_crc;
 nes_geometry_sender653 codec(.clk(clk),.reset(reset),.run(transform),.cells(cells),
  .base(cell_base),.generation(map_generation),.q(read_byte),.crc(map_crc),
  .address(addr652),.write_en(wen652),.write_data(wd652),.done(done652));
"""),
        (" reg [7:0] port_data;", """ reg [7:0] port_data;
 // The ingress checksum covers uncompressed words. The public checksum
 // covers exactly the output writes, including any existing BEGIN prefix.
 wire [15:0] folded=crc16(cell_write ?
     ((take_cell && cells==0) ? 16'hffff : map_crc) : block_crc,port_data);"""),
        ("end else if(wire_write)port_address={1'b0,wa652};","end else if(wire_write)port_address={1'b0,used[7:0]};"),

        ("    if(byte_valid)begin used<=used+1'b1;block_crc<=folded;end",""),
        ("   if(encoding)begin","""   if(cell_write)map_crc<=folded;
   else if(port_write)begin used<=used+1'b1;block_crc<=folded;end
   if(encoding)begin"""),

    ])

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),unified))
