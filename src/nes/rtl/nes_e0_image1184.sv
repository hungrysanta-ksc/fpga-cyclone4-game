// SPDX-License-Identifier: MIT
// Freeze all 16 bytes at command admission. The ascending response byte
// counter is used directly (wire order starts at offset three).
module nes_e0_image1184(
 input wire clk,load,
 input wire [15:0] accepted,retired,
 input wire [95:0] ack,
 input wire [3:0] pos,
 input wire advance,
 output wire [7:0] value
);
 wire [127:0] image={ack[71:0],retired[7:0],retired[15:8],
                      accepted[7:0],accepted[15:8],ack[95:72]};
 wire [1:0] lane=pos[1:0]+{1'b0,advance};
 wire [31:0] q;
 genvar i;
 generate for(i=0;i<4;i=i+1)begin:part
  altsyncram #(.operation_mode("DUAL_PORT"),.ram_block_type("M9K"),
    .intended_device_family("Cyclone IV E"),.width_a(32),.widthad_a(8),
    .numwords_a(256),.width_b(8),.widthad_b(10),.numwords_b(1024),
    .address_reg_b("CLOCK0"),.outdata_reg_b("UNREGISTERED"),
    .read_during_write_mode_mixed_ports("DONT_CARE")) mem(
    .clock0(clk),.address_a(8'b0),.wren_a(load),.data_a(image[i*32+:32]),
    .address_b({8'd0,lane}),.q_b(q[i*8+:8]),.rden_b(1'b1),
    .clocken0(1'b1),.clocken1(1'b1),.byteena_a(1'b1),.aclr0(1'b0),.aclr1(1'b0),
    .addressstall_a(1'b0),.addressstall_b(1'b0));
 end endgenerate
 assign value=q[pos[3:2]*8+:8];
endmodule
