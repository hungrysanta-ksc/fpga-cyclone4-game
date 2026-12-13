# SPDX-License-Identifier: MIT
"""1216: hold the queue word through SPI serialization without another shifter."""
from pathlib import Path
import sys
from build_nes_direct1215 import direct, build, replace


def borrow(b):
    direct(b)
    # The source is allowed to advance after acceptance. Keep one snapshot
    # during partial writes and read its addressed lane instead of shifting.
    replace(b/"nes_native_queue1191.sv",[
        ("assign qmem_wdata=incoming[95:88];",
         "assign qmem_wdata=incoming[95-position*8 -: 8];"),
        ("end else if(qmem_done && qmem_we)incoming<={incoming[87:0],8'd0};","end")])
    # The return toggle is the lease on assembled. The last byte is written
    # to block RAM on the SAME edge that acknowledges the queue record.
    # The existing assembled->SPI max-delay constraint still covers the mux.
    replace(b/"nes_native_spi165.sv",[
        ("reg [95:0] held;",""),
        ("wire [7:0] pack_byte=held[95:88];","""wire [95:0] fields={record_data[95:93],record_data[76:64],
                              record_data[92:77],record_data[63:0]};
 wire [7:0] pack_byte=fields[95-position*8 -: 8];"""),
        ("assign record_ready=!reset&&!sealed&&!encoding&&used<=244;",
         """wire begin_record=!reset&&!sealed&&!encoding&&used<=244;
 assign record_ready=!reset && encoding && position==11;"""),
        ("encoding<=0;held<=0;position","encoding<=0;position"),
        ("if(record_valid&&record_ready)","if(record_valid&&begin_record)"),
        ("     held<={record_data[95:93],record_data[76:64],record_data[92:77],record_data[63:0]};\n",""),
        ("held<={held[87:0],8'd0};position","position")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),borrow))
