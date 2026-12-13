# SPDX-License-Identifier: MIT
"""Direct checked maps on warm banks, ordinary four-word records on cold input."""
import sys
from pathlib import Path
from build_nes_unified1214 import unified,build,replace


def direct(b):
    unified(b)
    # Do not condition readiness on the current logical frame number.
    # The journal clears both valid bits on STOP, including after display.
    replace(b/"nes_port1207.sv",[
        ("output wire shared_req","output wire warm_map,shared_req"),
        (" reg reject;", """ reg reject;
 assign warm_map=busy && !cold && !fault && !failed && !reject && !stop;""")])
    for name in ("nes_native_frame201","nes_native_capture201"):
        replace(b/(name+".sv"),[("output wire cart_hit,","output wire cart_hit,warm_map,")])
    replace(b/"nes_native_frame201.sv",[(".dout(cart_out),",".warm_map(warm_map),.dout(cart_out),")])
    replace(b/"nes_live_joint.sv",[
        ("nes_native_capture201 native_frame(","wire warm_map;\nnes_native_capture201 native_frame(.warm_map(warm_map),"),
        ("native_export(.early_capture","native_export(.warm_map(warm_map),.early_capture")])
    # A rejected D3 or failed export can arrive after the display ACK.
    # Invalidate the journal once on a source error. Leave the queue and
    # mailbox alive to retire the ABORT record. Hard SPI faults still use
    # stream_reset in the top and require the normal transport reset.
    cap=b/"nes_native_capture201.sv"
    replace(cap,[("nes_native_frame201 #(.TILE_QUERY(0)) frame(",
      """wire invalidate;
 nes_late1215 quarantine(.clk(clk),.reset(reset),.stop(cart_stop),
     .error(export_error),.invalidate(invalidate));
 nes_native_frame201 #(.TILE_QUERY(0)) frame(.cart_stop(invalidate),""")])
    with cap.open("a") as fp:
        fp.write("""
module nes_late1215(input wire clk,reset,stop,input wire [3:0] error,
 output wire invalidate);
 reg seen;
 always @(posedge clk)seen<=!reset && |error;
 assign invalidate=stop || ((|error) && !seen);
endmodule
""")
    exp=b/"nes_native_export203.sv"
    replace(exp,[
        ("input wire cancel,early_capture","input wire warm_map,cancel,early_capture"),
        (" reg deferred;", """ reg deferred;
 // Use only the checked target's lease. Never switch to omission after
 // transmitting part of a map, even if a previous ACK arrives meanwhile.
 wire omit=deferred && query_kind==0 && query_index==0 && warm_map &&
           (!frame_owned || (geometry_valid && !exception_count && palette_count==1));"""),
        ("query=state==ASK&&","query=state==ASK&&!omit&&"),
        ("{16'h2234,group_count","{(state==COUNTS && !records ? 16'h2238 : 16'h2234),group_count"),
        ("tx_data[95:72]={7'd0,frame_owned && query_index==limit,held_data[15:0]};",
         "tx_data[95:93]=0;tx_data[76:64]=13'h1000|pack_start;"),
        ("ASK:if(deferred && query_index>=limit", """ASK:if(omit)begin
      if(frame_owned)state<=COUNTS;
    end else if(deferred && query_index>=limit"""),
        ("else begin held_data<=data;pack_count<=1;records<=records+1'b1;query_index<=query_index+1'b1;state<=VALUE;end",
         """else begin
       held_data<=pack_count==0 ? data : {held_data[47:0],data[15:0]};
       pack_count<=pack_count+1'b1;records<=records+1'b1;query_index<=query_index+1'b1;
       state<=pack_count==3 ? VALUE : ASK;
      end""")])
    # No variable-length map cells in scratch. Payload lengths are still
    # checked by the SPI endpoint and by the linked ARM receiver.
    q=b/"nes_native_queue1191.sv"
    s=q.read_text()
    replace(q,[
        ("assembled and reading_map","assembled"),
        ("reg map,write_end;","reg write_end;"),
        ("map ? position==2 : position==11","position==11"),
        ("     map<=src_data[95:93]==0;",""),
        ("prefer_read,reading_map,check_pending","prefer_read,check_pending"),
        (s[s.index(" // For map,"):s.index(" wire [15:0] checksum")]," assign dst_data=assembled;\n"),
        ("!reading_map && decoded","decoded"),
        ("""           reading_map<=qmem_rdata[7:5]==0;
           read_left<=qmem_rdata[7:5]==0 ? 4'd2 : 4'd11;""","           read_left<=4'd11;")])
    replace(b/"board.sdc",[("assembled* reading_map*","assembled*")])
    spi=b/"nes_native_spi165.sv"
    s=spi.read_text()
    def span(a,z):
        i=s.index(a)
        return s[i:s.index(z,i)]
    replace(spi,[
        ("buffer[0:511]","buffer[0:255]"),
        ("0:width=2;1,5:width=1;","0:width=8;1,5:width=1;"),
        (" reg [15:0] map_generation;",""),
        (span(" reg cell_tail,"," (* async_reg")," assign record_ready=!reset&&!sealed&&!encoding&&used<=244;\n"),
        (span(" wire transform="," reg [7:0] shift,command"),""" wire available=sealed;
 wire [8:0] public_size=used;
 wire [15:0] public_crc=block_crc;
 always @(posedge clk)begin
  if(!reset && write_serial)buffer[used[7:0]]<=pack_byte;
  else read_byte<=buffer[cursor[7:0]];
 end
"""),
        (span("cell_tail<=0;cell_last<=0;","terminal<=0;"),""),
        (span("   if(take_cell)begin","     if(used==0)begin"),"   if(record_valid&&record_ready)begin\n"),
        (span("   if(cell_write)map_crc","   if(encoding)begin"),
         "   if(write_serial)begin used<=used+1'b1;block_crc<=crc16(block_crc,pack_byte);end\n"),
        ("cell_base<=cell_base+cells;prepared<=end_block;end_block<=0;cells<=0;","prepared<=end_block;end_block<=0;")])
    # No geometry codec or its auxiliary RAM is instantiated.
    (b/"nes_geometry_sender653.sv").write_text("// Legacy SPI compressor removed.\n")


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),direct))
