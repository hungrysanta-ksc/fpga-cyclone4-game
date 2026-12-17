# SPDX-License-Identifier: MIT
"""One SRAM stepper and bitwise E1 residue on the 1217 board."""
from pathlib import Path
import sys
from build_nes_service1217 import compact, replace, build


def shared(b):
    compact(b)
    # A read frees its old address. Reserving that address is equivalent
    # to next_writer != reader, including both discontinuous wrap points.
    replace(b/"nes_native_queue1191.sv",[
        ("wire [12:0] next_writer=advance(writer);","reg [12:0] reserved;"),
        ("assign qmem_addr=qmem_we?writer:reader;", """assign qmem_addr=qmem_we?writer:reader;
 wire [12:0] next_addr=advance(qmem_addr);"""),
        ("reader<=13'h880;","reserved<=13'h1fff;reader<=13'h880;"),
        ("next_writer!=reader","writer!=reserved"),
        ("writer<=next_writer;","writer<=next_addr;"),
        ("reader<=advance(reader);","reserved<=reader;reader<=next_addr;")])
    # No E1 can complete during E0, so accepted is stable through the
    # snapshot. Retirements can occur, and still require their own latch.
    replace(b/"nes_e0_store1194.sv",[
        ("reg [15:0] saved_accepted,saved_retired;", "reg [15:0] saved_retired;"),
        ("saved_accepted<=accepted;",""),
        ("saved_accepted[15:8]","accepted[15:8]"),
        ("saved_accepted[7:0]","accepted[7:0]")])
    # Feed the big-endian check bytes into the same CCITT shift register.
    # Unpublished tail bytes are inaccessible, including on a short packet.
    # Neither byte of the CRC can wrap and overwrite a 255/256-byte payload.
    spi=b/"nes_sink_spi165.sv"
    text=spi.read_text()
    last="      else if(byte_count==expected_length+2)received_crc[7:0]<=incoming;"
    tail=text[text.index("      if(byte_count<=14||byte_count<=expected_length)"):text.index(last)+len(last)]
    replace(spi,[
        ("request_crc,received_crc;","request_crc;"),
        ("request_crc<=16'hffff;received_crc<=0;snapshot","request_crc<=16'hffff;snapshot"),
        ("payload_high<=0;received_crc<=0;","payload_high<=0;"),
        ("received_crc==request_crc","request_crc==0"),
        ("received_crc!=request_crc","request_crc!=0"),
        ("byte_count!=0 && (byte_count<=14 || byte_count<=expected_length)","byte_count!=0"),
        (tail,"""      if(can_write&&!map1186&&byte_count<=256)
        buffer[{accepted[1:0],(byte_count[7:0]-8'd1)}]<=incoming;""")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),shared))
