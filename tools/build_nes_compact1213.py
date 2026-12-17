# SPDX-License-Identifier: MIT
"""1213: a single compact map representation up to the SPI encoder."""
import sys
from pathlib import Path
from build_nes_borrow1212 import borrowed,build,replace


def compact_input(b):
    borrowed(b)
    # SRAM wire order. Kind 0 uses only the leading three bytes. No
    # generation/coordinate mux on the read side or per-cell counter.
    replace(b/"nes_native_export203.sv",[
        ("tx_data[95:93]=0;tx_data[76:64]=pack_start;tx_data[63]=frame_owned && query_index==limit;",
         "tx_data[95:72]={7'd0,frame_owned && query_index==limit,held_data[15:0]};")
    ])
    q=b/"nes_native_queue1191.sv"
    replace(q,[
        ("assembled, reading_map, generation and cell_index","assembled and reading_map"),
        (" reg posted;",""),
        ("     if(src_data[95:93]==0)incoming[95:72]<={7'd0,src_data[63],src_data[15:0]};",""),
        ("reg [15:0] generation,write_crc","reg [15:0] write_crc"),
        (" reg [12:0] cell_index;",""),
        ("""assign dst_data = reading_map
     ? {3'd0,generation,cell_index,assembled[16],47'd0,assembled[15:0]}
     : assembled;""","""// For map, bits 92:17 are stale. The SPI input only consumes
 // the kind, last flag and two data bytes.
 assign dst_data={reading_map ? 3'd0 : assembled[95:93],assembled[92:0]};"""),
        ("posted<=0;dst_valid<=0;","dst_valid<=0;"),
        ("generation<=0;cell_index<=0;",""),
        ("""if(dst_valid && dst_ready)begin
       dst_valid<=0;posted<=1;
     end
     if(posted && dst_ready)begin
       posted<=0;
       if(reading_map)cell_index<=cell_index+1'b1;
     end""","if(dst_valid && dst_ready)dst_valid<=0;"),
        ("""             if(!reading_map && decoded[95:93]==7 && decoded[76:64]==0)begin
               generation<=decoded[92:77];cell_index<=0;
             end
""","")
    ])
    replace(b/"board.sdc",[("assembled* generation* cell_index* reading_map*","assembled* reading_map*")])
    spi=b/"nes_native_spi165.sv"
    # First block after BEGIN is at zero. Only an accepted D2 can advance
    # the base. A repeated D1, ABORT and an unaccepted POP cannot move it.
    replace(spi,[
        ("""    if(!cells)cell_base<=record_data[76:64];
    map_generation<=record_data[92:77];
    cell_last<=record_data[63]""","""    cell_last<=record_data[16]"""),
        ("    if(record_data[95:93]==7 && record_data[76:64]==2)cells<=0;",
         """    if(record_data[95:93]==7 && record_data[76:64]==2)cells<=0;
    if(record_data[95:93]==7 && record_data[76:64]==0)begin
      cell_base<=0;map_generation<=record_data[92:77];
    end"""),
        ("else begin prepared<=end_block;", "else begin cell_base<=cell_base+cells;prepared<=end_block;")
    ])

def direct_raw(b):
    compact_input(b)
    spi=b/"nes_native_spi165.sv"
    # Raw cells never enter the ordinary 96-bit shifter. Use the same CRC
    # as ordinary writes, continuing from the optional BEGIN prefix.
    text=spi.read_text()
    shift=text[text.index("   end else if(raw_load)"):text.index("   if(encoding)begin")]
    replace(spi,[
        (""" wire raw_load,raw_emit,raw_format;
 wire [15:0] cell_word;wire [12:0] group_start;wire [2:0] group_count;""",
         " wire raw_format;"),
        ("wire [15:0] folded=crc16(encoding?block_crc:crc_arg,encoding?pack_byte:crc_byte);",
         """wire raw_byte=active && wen652 && raw_format;
 wire [15:0] folded=crc16(encoding || raw_byte ? block_crc:crc_arg,
                         encoding ? pack_byte : raw_byte ? wd652 : crc_byte);"""),
        (""".folded(folded),.serial_busy(encoding),.raw_load(raw_load),
  .raw_emit(raw_emit),.raw(raw_format),.cell_word(cell_word),.group_count(group_count),.group_start(group_start)""",
         ".folded(folded),.raw(raw_format)"),
        ("port_address=active?addr652:{1'b0,spi_index};",
         """// Raw payload is big endian, cell scratch is little endian.
  port_address=active?(addr652 ^ {8'd0,raw_format}):{1'b0,spi_index};"""),
        (shift,"   end\n"),
        ("    if(byte_valid)begin used<=used+1'b1;block_crc<=folded;end",""),
        ("   if(encoding)begin","""   if(write_serial || raw_byte)begin used<=used+1'b1;block_crc<=folded;end
   if(encoding)begin""")
    ])
    codec=b/"nes_geometry_sender653.sv"
    text=codec.read_text()
    ports=text[text.index(" input wire serial_busy"):text.index("output reg raw,")]
    raw=text[text.index(" assign raw_load="):text.index(" assign write_address=")]
    stream=text[text.index("    STREAM:if(raw)"):text.index("    COMMAND:if(index==cells)")]
    tail=text[text.index("    RAW_EMIT:state"):text.index("    FINISHED:state")]
    replace(codec,[
        ("and the host shifter","and the output port"),
        (ports," "),
        (raw,""" // The scratch address stays at the first byte during the
 // four-byte header and optional leading zero padding.
 wire [12:0] group_start=base+{address[7:3],2'b00};
"""),
        ("STREAM:begin write_en=write_en && !raw;write_data=q;end",
         """STREAM:write_data=q;
   RAW_EMIT:case(index[1:0])
     0:write_data={4'h1,group_start[11:8]};
     1:write_data=group_start[7:0];
     2:write_data=generation[15:8];
     3:write_data=generation[7:0];
   endcase
   RAW_WAIT:write_data=0;"""),
        ("else if(fallback)begin raw<=1;fetch(9'd256,STREAM);end",
         """else if(fallback)begin
       raw<=1;address<=9'd256;outpos<=prefix;index<=0;state<=RAW_EMIT;
     end"""),
        (stream,"""    STREAM:if(raw && advanced=={cells,1'b0})state<=FINISHED;
     else if(raw && address[2:0]==7)begin
       address<={1'b1,advanced};index<=0;state<=RAW_EMIT;
     end else if(!raw && advanced=={index,1'b0})state<=COMMAND;
     else fetch({1'b1,advanced},STREAM);
"""),
        (tail,"""    RAW_EMIT:if(index[1:0]!=3)index<=index+1'b1;
     else if(address[7:3]==cells[6:2])begin
       // Last partial group has 1..3 words. Pad to four words.
       index<={cells[1:0],1'b0};state<=RAW_WAIT;
     end else fetch(address,STREAM);
    RAW_WAIT:if(index[2:0]==7)fetch(address,STREAM);
     else index<=index+1'b1;
""")
    ])


def literal_only(b):
    # The v650 decoder accepts a single literal run of up to 128 cells.
    # Reuse that command also when no distance matches. Maximum here is 84.
    compact_input(b)
    spi=b/"nes_native_spi165.sv"
    codec=b/"nes_geometry_sender653.sv"

    def span(path,start,end):
        text=path.read_text()
        pos=text.index(start)
        return text[pos:text.index(end,pos)]

    replace(spi,[
        (span(spi," wire raw_load,"," reg cell_tail"),""),
        (span(spi,".folded(folded),.serial_busy"," assign crc652="),
         ".folded(folded));\n assign packed652=1'b1;\n"),
        (span(spi,"   end else if(raw_load)","   if(encoding)begin"),"   end\n")
    ])
    replace(codec,[
        ("Raw fallback reuses that same sequential byte reader and the host shifter.",
         "Unmatched blocks also use the existing literal command."),
        (span(codec," input wire serial_busy"," output reg [8:0] address"),""),
        ("RAW_EMIT=10,RAW_WAIT=11,FINISHED=12","FINISHED=10"),
        ("reg wait_read,matched;","reg wait_read;"),
        (" wire fallback=index==cells && !matched;",""),
        (span(codec," assign raw_load="," assign write_address="),""),
        ("committing && !fallback &&","committing &&"),
        ("STREAM:begin write_en=write_en && !raw;write_data=q;end","STREAM:write_data=q;"),
        ("matched<=0;raw<=0;",""),
        ("     else if(fallback)begin raw<=1;fetch(9'd256,STREAM);end",""),
        (span(codec,"    STREAM:if(raw)","    COMMAND:if(index==cells)"),
         """    STREAM:if(advanced=={index,1'b0})state<=COMMAND;
     else fetch({1'b1,advanced},STREAM);
"""),
        ("matched<=1;index<=","index<="),
        (span(codec,"    RAW_EMIT:state","    FINISHED:state"),"")
    ])


if __name__=="__main__":
    generate={"raw":direct_raw,"literal":literal_only}[sys.argv[2] if len(sys.argv)>2 else "literal"]
    raise SystemExit(build(Path(sys.argv[1]),generate))
