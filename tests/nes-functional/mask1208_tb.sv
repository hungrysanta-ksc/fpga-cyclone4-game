// SPDX-License-Identifier: MIT
// No clock needed. Evaluate the actual synthesized function against the
// old signed row rule for every origin, orientation and individual source.
`timescale 1ns/1ps
module mask1208_tb;
 bit clk,reset,stop,start,seal,valid_geometry,line,patched,changed,copying,sprite;
 bit [7:0] y,count;
 bit [5:0] group_no,col,x;
 bit [14:0] cell_in;
 bit [6:0] spr_index;
 bit [48:0] spr_data;
 wire map_put,obj_put,issue,done,fault;
 wire [10:0] word_at;
 wire [15:0] value;
 wire [31:0] oam;
 wire [6:0] oam_index;
 wire [7:0] slot,mask;
 wire [12:0] tag;
 wire shared_req,sampled;
 wire [6:0] shared_index;
 nes_stream1206 dut(.shared_grant(1'b0),.shared_data(49'd0),.*);
 integer n=0;
 task automatic compare(input integer sy,flip,bits);
   bit invalid;
   integer row,j;
   begin
     invalid=bits==0;
     for(j=0;j<8;j=j+1)begin
       row=sy+(flip?7-j:j);
       if(bits[j] && (row<0 || row>=224 || dut.patches[row]))invalid=1;
     end
     spr_data=0; spr_data[21:13]=sy; spr_data[37]=flip; spr_data[45:38]=bits;
     if(dut.bad_mask(spr_data,dut.patches)!==invalid)$fatal(1,"mask %d %d %d",sy,flip,bits);
     n++;
   end
 endtask
 initial begin
   for(integer sy=-256;sy<256;sy++)for(integer flip=0;flip<2;flip++)begin
     for(integer line_no=-1;line_no<224;line_no++)begin
       dut.patches=0;
       if(line_no>=0)dut.patches[line_no]=1;
       for(integer bit_no=0;bit_no<8;bit_no++)compare(sy,flip,1<<bit_no);
     end
     dut.patches={28{8'h5a}};
     for(integer bits=0;bits<256;bits++)compare(sy,flip,bits);
   end
   $display("PASS1208 masks %0d",n);$finish;
 end
endmodule
