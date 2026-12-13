// SPDX-License-Identifier: MIT
// SRAM scratch is private to this transport. $7a000/$7b000 are the
// inactive/display maps, $7c000+$880 and $7d000+$880 are queue suffixes.
// SNES_SYSCLK only. Latch ownership through setup, strobe and hold.
module nes_sram1211(
 input wire clk,reset,qmem_req,qmem_we,hreq,hwe,
 input wire [12:0] qmem_addr,haddr,input wire [7:0] qmem_wdata,hdata,
 output wire [7:0] qmem_rdata,hrdata,output wire qmem_done,hdone,
 output wire [18:0] ram_addr,inout wire [7:0] ram_data,output wire soen,swen);
 reg [1:0] phase;
 reg queue,writing;
 reg [12:0] addr;
 reg [7:0] data;
 wire active=!reset && phase!=0;
 wire pick=qmem_req && (!hreq || !queue);
 assign ram_addr={4'hf,queue,!queue,addr};
 assign ram_data=active && writing ? data:8'hzz;
 assign swen=!(active && writing && phase==2);
 assign soen=!active || writing;
 assign hrdata=ram_data;
 assign qmem_rdata=ram_data;
 assign qmem_done=active && queue && phase==3;
 assign hdone=active && !queue && phase==3;
 always @(posedge clk)begin
   if(reset)begin phase<=0;queue<=0;end
   else if(active)phase<=phase+1'b1;
   else if(hreq || qmem_req)begin
     phase<=1;queue<=pick;
     addr<=pick?qmem_addr:haddr;
     data<=pick?qmem_wdata:hdata;
     writing<=pick?qmem_we:hwe;
   end
 end
endmodule
