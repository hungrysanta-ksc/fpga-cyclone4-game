// SPDX-License-Identifier: MIT
// The 1191 input queue still owns the same external SRAM suffixes.
// One transaction per request. No concurrent access by the retired row port.
module nes_queue_ram1208(
 input wire clk,reset,qmem_req,qmem_we,
 input wire [12:0] qmem_addr,input wire [7:0] qmem_wdata,
 output wire [7:0] qmem_rdata,output wire qmem_done,
 output wire [18:0] ram_addr,inout wire [7:0] ram_data,output wire soen,swen);
 reg [2:0] phase;
 reg [12:0] addr;
 reg [7:0] data;
 reg writing;
 wire active=!reset && phase!=0;
 assign ram_addr={6'b111110,addr};
 assign soen=!active || writing;
 assign swen=!active || !writing || !(phase==2 || phase==3);
 assign ram_data=active && writing ? data:8'hzz;
 assign qmem_rdata=ram_data;
 assign qmem_done=active && phase==5;
 always @(posedge clk)begin
   if(reset || qmem_done)phase<=0;
   else if(active)phase<=phase+1'b1;
   else if(qmem_req)begin
     phase<=1;addr<=qmem_addr;data<=qmem_wdata;writing<=qmem_we;
   end
 end
endmodule
