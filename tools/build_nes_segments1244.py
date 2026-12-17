# SPDX-License-Identifier: MIT
"""Fit one 20+12+224 B legacy tile segment in each existing E1 queue page."""
from pathlib import Path
import sys
from build_nes_restart1244 import stage as prior, build, replace


def stage(b):
    prior(b)
    replace(b/"nes_sink_spi165.sv",[
        (" reg map1186,interrupted1186;", """ reg map1186,interrupted1186;
 // On the wire p[12] includes the descriptor and tile bytes. The CPU
 // receives a normal op 7 packet of length 20 and two additional views.
 reg tile_packet,bad_length;
 always @(posedge clk)begin
  if(ss[1])begin tile_packet<=0;bad_length<=0;end
  else if(byte_step && command==8'he1)case(byte_count)
   1:tile_packet<=incoming==7;
   15:bad_length<=incoming==0 || incoming[3:0]!=0 ||
         payload_size!=incoming+8'd16 || incoming>224;
   16:if(incoming!=0)bad_length<=1;
   default:;
  endcase
 end"""),
        ("payload_high||payload_size>240","payload_high||(tile_packet&&bad_length)||payload_size>240"),
        ("<=expected_length[8:0];accepted", """<=tile_packet ?
       {1'b1,payload_size-8'd16} : expected_length[8:0];accepted"""),
        ("}]<=incoming;","}]<=tile_packet && byte_count==13 ? 8'd4 : incoming;")])
    replace(b/"nes_sink_bus165.sv",[
        (" wire packet_drive=packet_select&&packet_ready&&{1'b0,address[7:0]}<packet_length&&tag==address;", """ // 256 ordinary bytes is 9'h100; 9'h110..1e0 denotes a tile.
 wire tile=packet_length[8] && |packet_length[7:0];
 wire [8:0] visible_length=tile ? 9'd20 : packet_length;
 wire descriptor=address[23:4]==20'h00604 && address[3:2]!=3;
 wire pixels=address[23:8]==16'h4008;
 wire tile_port=tile && (descriptor || (pixels && address[7:0]<packet_length[7:0]));
 wire packet_drive=((packet_select && {1'b0,address[7:0]}<visible_length) ||
                    tile_port) && packet_ready && tag==address;"""),
        ("(control||address==24'h00606b", "(control||address==24'h00606b||address[23:2]==22'h1813||address==24'h006050"),
        ("assign packet_address=address_sync[7:0];","""assign packet_address=address_sync[11] ? address_sync[7:0]+8'd32 :
          !address_sync[22] ? 8'd20+address_sync[3:0] : address_sync[7:0];"""),
        ("rom_select||packet_select||verify_status","rom_select||packet_select||tile_port||verify_status"),
        ("control_data=packet_length[7:0]", "control_data=visible_length[7:0]"),
        ("{7'd0,packet_length[8]}","{7'd0,visible_length[8]}")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
