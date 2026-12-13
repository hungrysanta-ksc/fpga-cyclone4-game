// SPDX-License-Identifier: MIT
// Twelve live ACK bytes and their immutable E0 view share a dual-port M9K.
// The checker and writes are exclusive on port A. SPI reads the snapshot on B.
module nes_e0_store1194(
 input wire clk,reset,load,ack_valid,first_write,write_ack,
 input wire [3:0] write_index,check_index,
 input wire [7:0] write_byte,
 input wire [15:0] accepted,retired,
 input wire [3:0] pos,input wire advance,
 output wire [7:0] value,output reg [7:0] check_byte
);
 (* ramstyle="M9K, no_rw_check" *) reg [7:0] bytes[0:31];
 reg live_bank,frozen_bank;
 reg [15:0] saved_accepted,saved_retired;
 // Each full ACK writes all twelve bytes and validates them before exposure.
 // A partial ACK is masked on E0 and stays in its working bank. Allocate the
 // other bank on its first write even when that write collides with a snapshot.
 wire write_bank=first_write ? !(load && ack_valid ? live_bank : frozen_bank) : live_bank;
 wire [4:0] a=write_ack?{write_bank,write_index}:{live_bank,check_index};
 wire [3:0] next_pos=pos+{3'b0,advance};
 wire [3:0] read_index=next_pos-4'd7;
 // Positions outside the ACK use the dedicated counter registers.
 reg [7:0] reply_byte;
 always @(posedge clk)begin
   if(write_ack)bytes[a]<=write_byte;
   check_byte<=bytes[a];
   reply_byte<=bytes[{frozen_bank,read_index}];
 end
 always @(posedge clk or posedge reset)begin
   if(reset)begin live_bank<=0;frozen_bank<=0;end
   else begin
     if(load && ack_valid)frozen_bank<=live_bank;
     if(write_ack)live_bank<=write_bank;
   end
 end
 always @(posedge clk)if(load)begin saved_accepted<=accepted;saved_retired<=retired;end
 assign value=pos==3?saved_accepted[15:8]:pos==4?saved_accepted[7:0]:
              pos==5?saved_retired[15:8]:pos==6?saved_retired[7:0]:reply_byte;
endmodule
