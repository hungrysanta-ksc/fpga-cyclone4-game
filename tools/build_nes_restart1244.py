# SPDX-License-Identifier: MIT
"""Add the direct-to-E1 session boundary to the 1242 board."""
import sys
from pathlib import Path
from build_nes_palette1242 import stage as previous, build, replace


def stage(b):
    previous(b)
    replace(b/"nes_sink_bus165.sv",[
        ("module nes_sink_bus165(","""module nes_sink_bus165(
 output wire abandon,stop_read,empty_read,"""),
        (" wire tr_read=", """ // All three events are captured at the end of a synchronized bus cycle.
 assign abandon=active && write_sync && !write_previous && read_previous &&
                address_previous==24'h00606b;
 assign stop_read=active && read_sync && !read_previous && write_previous &&
                address_previous==24'h006001;
 assign empty_read=active && read_sync && !read_previous && write_previous &&
                address_previous==24'h006000;
 wire tr_read="""),
        ("(control||verify_cmd", "(control||address==24'h00606b||verify_cmd")])
    replace(b/"nes_sink_bridge165.sv",[
        ("module nes_sink_bridge165(","module nes_sink_bridge165(output wire abandon_hold,"),
        (" nes_sink_spi165 endpoint(", """ wire abandon,stop_read,empty_read;
 nes_sink_spi165 endpoint(.abandon(abandon),.stop_read(stop_read),.empty_read(empty_read),
  .abandon_hold(abandon_hold),"""),
        (" nes_sink_bus165 bus(", """ nes_sink_bus165 bus(.abandon(abandon),.stop_read(stop_read),.empty_read(empty_read),"""),
        (".active(host_ready),.stop(stop)",".active(host_ready),.stop(stop||abandon_hold)")])
    replace(b/"fxpak_nes_screen137_top.sv",[
        ("wire cart_hit,cart_stop;", "wire cart_hit,cart_stop,abandon_hold;"),
        (".raw_reset(core_reset||!run_enable||sink_fault||native_spi_fault)",
         ".raw_reset(core_reset||!run_enable||sink_fault||native_spi_fault||abandon_hold)"),
        (" nes_sink_bridge165 sink(", " nes_sink_bridge165 sink(.abandon_hold(abandon_hold),")])
    protocol=(Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_restart1244.svh").read_text()
    replace(b/"nes_sink_spi165.sv",[
        ("module nes_sink_spi165(","module nes_sink_spi165(input wire abandon,stop_read,empty_read,output wire abandon_hold,"),
        (" wire full=used==4;", " wire full=used==4;\n reg [1:0] restart;"),
        ("assign packet_ready=used", "assign packet_ready=restart==0 && used"),
        (" wire ours=", protocol+"\n wire ours="),
        ("flags={fault,3'd0,", "flags={fault,1'b0,restart,"),
        ("     else if(map1186)begin","     else if(restart!=0)begin end\n     else if(map1186)begin"),
        ("    end\n   end\n  end\n end\nendmodule", """    end
   end
   // Discard the entire old epoch, including partial identity and CRC state.
   // Never drop a sticky hardware fault to make a recovery appear successful.
   if(abandon || restart!=0)begin
    accepted<=0;retired<=0;checking<=0;progress<=0;
    ack_valid<=0;ack_mask<=0;signature_lo<=0;signature_hi<=0;
   end
  end
 end
endmodule""")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
