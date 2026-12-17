# SPDX-License-Identifier: MIT
"""Read the low eight bytes of the held source word on two M9K byte ports."""
from build_nes_verify1183 import replace


def stage_mailbox(board):
    # The 64-byte list is a small fixed ROM. Use LUTs here so both variable
    # byte lanes fit in the three M9Ks released by the parallel E0 snapshot.
    replace(board / 'nes_sink_bus165.sv', [(' (* romstyle="M9K" *) reg [7:0] list_rom',
                                             ' reg [7:0] list_rom')])
    path = board / 'nes_native_queue1191.sv'
    source = path.read_text()
    old_byte = source[source.index(' assign qmem_wdata=map'):source.index(' assign in_ready=')]
    replace(path, [
        ('wire [95:0] incoming;', 'wire [31:0] header;'),
        ('nes_native_mailbox165 #(.WIDTH(96))', 'nes_native_mailbox165 #(.WIDTH(32))'),
        ('.src_data(src_data)', '.src_data(src_data[95:64])'),
        ('.dst_data(incoming)', '.dst_data(header)'),
        ('wire map=incoming[95:93]==0;', 'wire map=header[31:29]==0;'),
        ("wire write_end=incoming[95:93]==7 && incoming[76:64]==1;",
         "wire write_end=header[31:29]==7 && header[12:0]==1;"),
        (old_byte, ''' // The header follows the original synchronized mailbox. The RAM write
 // occurs at that same source handshake. The request and acknowledgement
 // still guarantee that the RAM word is stable until its last byte retires.
 wire [1:0] next_lane=(qmem_req && qmem_we && qmem_done)
                         ? (write_last?2'd0:position[1:0]+2'd1) : position[1:0];
 wire [7:0] middle,low;
 wire [1:0] middle_address=~next_lane;
 wire [1:0] low_address=map?2'd2-next_lane:~next_lane;
 genvar half;
 generate for(half=0;half<2;half=half+1)begin:byte_port
   wire [7:0] q;
   altsyncram #(.operation_mode("DUAL_PORT"),.ram_block_type("M9K"),
     .intended_device_family("Cyclone IV E"),.width_a(32),.widthad_a(8),
     .numwords_a(256),.width_b(8),.widthad_b(10),.numwords_b(1024),
     .address_reg_b("CLOCK1"),.outdata_reg_b("UNREGISTERED"),
     .read_during_write_mode_mixed_ports("DONT_CARE")) word_ram(
     .clock0(src_clk),.clock1(dst_clk),.address_a(8'd0),
     .wren_a(src_valid && src_ready && !reset),.data_a(src_data[32*half+:32]),
     .address_b({8'd0,half==0?low_address:middle_address}),.q_b(q),.rden_b(1'b1),
     .clocken0(1'b1),.clocken1(1'b1),.byteena_a(1'b1),.aclr0(1'b0),.aclr1(1'b0),
     .addressstall_a(1'b0),.addressstall_b(1'b0));
   if(half==0)assign low=q;
   else assign middle=q;
 end endgenerate
 assign qmem_wdata=map ? (position==0?{7'd0,middle[7]}:low)
                  : position[3]?low:position[2]?middle:header[31-position[1:0]*8 -: 8];
''')
    ])
