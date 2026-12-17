# SPDX-License-Identifier: MIT
"""Use the SRAM queue's assembly register as its held destination word."""
from build_nes_verify1183 import replace


def apply_queue(board):
    queue = board / "nes_native_queue1191.sv"
    replace(queue, [
        ("output reg [95:0] dst_data", "output wire [95:0] dst_data"),
        ("reg prefer_read,reading_map,last_cell,check_pending;",
         "reg prefer_read,reading_map,check_pending;"),
        ("reg [87:0] partial;", "reg [95:0] assembled;"),
        ("wire [95:0] decoded={partial,qmem_rdata};",
         """wire [95:0] decoded={assembled[87:0],qmem_rdata};
 // No new SRAM read starts while a completed output is stalled. Keep its
 // bytes in the same shift register until the destination samples them.
 assign dst_data = reading_map
     ? {3'd0,generation,cell_index,assembled[16],47'd0,assembled[15:0]}
     : assembled;"""),
        ("if(dst_ready)dst_valid<=0;", """if(dst_valid && dst_ready)begin
       dst_valid<=0;
       if(reading_map)cell_index<=cell_index+1'b1;
     end"""),
        ("partial<={partial[79:0],qmem_rdata};", "assembled<=decoded;"),
        ("reading_map<=qmem_rdata[7:5]==0;last_cell<=qmem_rdata[0];",
         "reading_map<=qmem_rdata[7:5]==0;"),
        ("""if(reading_map)begin
               dst_data<={3'd0,generation,cell_index,last_cell,47'd0,partial[7:0],qmem_rdata};
               cell_index<=cell_index+1'b1;
             end else begin
               dst_data<=decoded;
               if(decoded[95:93]==7 && decoded[76:64]==0)begin
                 generation<=decoded[92:77];cell_index<=0;
               end
             end""", """if(!reading_map && decoded[95:93]==7 && decoded[76:64]==0)begin
               generation<=decoded[92:77];cell_index<=0;
             end""")
    ])
