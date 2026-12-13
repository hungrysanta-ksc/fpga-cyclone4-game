# SPDX-License-Identifier: MIT
"""1212. Keep one queue assembly stable through actual host consumption."""
import sys
from pathlib import Path
from build_nes_window1207 import replace
from build_nes_sram1211 import external, build


def borrowed(b):
    external(b)
    q=b/"nes_native_queue1191.sv"
    replace(q,[
        ("nes_native_mailbox165 #(.WIDTH(96)) cdc", """// Use the two-way mailbox only for its request/acknowledge toggles.
 // assembled, reading_map, generation and cell_index cannot advance
 // until the synchronized ACK. The SPI encoder samples the held word.
 reg posted;
 assign host_data=dst_data;
 nes_native_mailbox165 #(.WIDTH(1)) cdc"""),
        (".src_data(dst_data)",".src_data(1'b1)"),
        (".dst_data(host_data)",".dst_data()"),
        ("wire can_read=writer!=reader && (!dst_valid || dst_ready);",
         "wire can_read=writer!=reader && !dst_valid && dst_ready;"),
        ("dst_valid<=0;position<=0;","posted<=0;dst_valid<=0;position<=0;"),
        ("""if(dst_valid && dst_ready)begin
       dst_valid<=0;
       if(reading_map)""","""if(dst_valid && dst_ready)begin
       dst_valid<=0;posted<=1;
     end
     if(posted && dst_ready)begin
       posted<=0;
       if(reading_map)"""),
    ])
    # Keep the independent input snapshot. Compact a map on acceptance;
    # every SRAM write then uses the same byte lane, including the last.
    text=q.read_text()
    src=text[text.index(" reg [95:0] incoming;"):text.index(" reg dst_valid;")]
    mux=text[text.index(" wire map=incoming"):text.index(" assign in_ready=")]
    replace(q,[(src,""),(mux,""" reg [95:0] incoming;
 reg map,write_end;
 wire write_last=map ? position==2 : position==11;
 assign qmem_wdata=incoming[95:88];
 assign src_ready=!reset && !in_valid;
 always @(posedge src_clk)begin
   if(reset || in_ready)in_valid<=0;
   else if(src_ready && src_valid)begin
     map<=src_data[95:93]==0;
     write_end<=src_data[95:93]==7 && src_data[76:64]==1;
     incoming<=src_data;
     if(src_data[95:93]==0)incoming[95:72]<={7'd0,src_data[63],src_data[15:0]};
     in_valid<=1;
   end else if(qmem_done && qmem_we)incoming<={incoming[87:0],8'd0};
 end
""")])
    spi=b/"nes_native_spi165.sv"
    replace(spi,[
        ("reg [7:0] cell_upper;",""),
        ("cell_upper<=0;",""),
        ("cell_upper<=record_data[15:8];",""),
        (".input_byte(cell_tail?cell_upper:",".input_byte(cell_tail?record_data[15:8]:"),
        ("port_data=cell_tail?cell_upper:","port_data=cell_tail?record_data[15:8]:"),
        ("assign record_ready=!cell_tail&&!reset&&!sealed&&!encoding&&used<=244;",
         """// Keep a map word borrowed until both writes have occurred.
 wire accept_word=!reset&&!sealed&&!encoding&&used<=244;
 assign record_ready=accept_word && (!record_valid || !map_cell || cell_tail);"""),
        ("wire take_cell=record_ready && record_valid && map_cell;",
         "wire take_cell=accept_word && record_valid && map_cell && !cell_tail;"),
        # Only D3 can release the producer after END. Latch its generation
        # once at END, keep it immovable through the host ACK handshake.
        ("reg [15:0] end_generation;",""),
        ("end_generation<=0;",""),
        ("end_generation<=record_data[92:77];","""begin
       if(prepared || ack_valid)fault<=1;
       else ack_generation<=record_data[92:77];
     end"""),
        ("end_generation!=offset","ack_generation!=offset"),
        ("ack_accept<=arg;ack_generation<=offset[15:0];","ack_accept<=arg;"),
    ])
    # The two frozen SDC lists overlap (87 + 96 payload pairs).
    removed=0
    for name in ("cdc181.sdc","cdc576.sdc"):
        sdc=b/name
        lines=sdc.read_text().splitlines()
        old=[l for l in lines if "nes_native_queue1191:native_records|nes_native_mailbox165:cdc|held[" in l]
        assert old and all("|received[" in l for l in old)
        removed+=len(old)
        sdc.write_text("\n".join(l for l in lines if l not in old)+"\n")
    assert removed==366
    sdc=b/"board.sdc"
    sdc.write_text(sdc.read_text()+"""
# Bound the held bus into every SPI endpoint (including the input RAM).
# Only the new data paths share this exception. Keep all toggle constraints.
set spi1212 [get_keepers {*|nes_native_spi165:native_spi|*}]
if {![get_collection_size $spi1212]} {error "missing input SPI"}
foreach src1212 {assembled* generation* cell_index* reading_map*} {
 set q1212 [get_registers [format {*|nes_native_queue1191:native_records|%s} $src1212]]
 if {![get_collection_size $q1212]} {error "missing queue payload $src1212"}
 set_max_delay 11.904 -from $q1212 -to $spi1212
 set_false_path -hold -from $q1212 -to $spi1212
}
""")


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),borrowed))
