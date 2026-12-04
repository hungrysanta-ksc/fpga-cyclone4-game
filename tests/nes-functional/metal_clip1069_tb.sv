// With BG clipped and OBJ visible, the shared SNES window may clip x<8
// only if all eight settled NES pixels there are backdrop colored.
`timescale 1ns/1ps
module metal_clip1069_tb;
 reg clk=0,reset=1,ce=0,start=0;reg [8:0] dot=0;
 reg [5:0] color=0;reg [7:0] mask=0;
 always #5 clk=!clk;
 wire ink,nonbg,needs;
 nes_patch_capture181 pixels(.clk(clk),.reset(reset),.release_frame(1'b0),
   .begin_frame(start),.source_fault(1'b0),.ppu_ce(ce),.generation_in(16'd1),
   .scanline(9'd8),.dot(dot),.color(color),.emphasis(3'd0),.backdrop(6'd0),
   .left_ink(ink),.non_backdrop(nonbg),.need_patch(needs),.query(1'b0));
 nes_native_raster181 raster(.clk(clk),.reset(reset),.release_packet(1'b0),
   .begin_packet(start),.end_packet(1'b0),.ppu_ce(ce),.source_fault(1'b0),
   .scanline(9'd8),.dot(dot),.scroll_v(15'd0),.scroll_t(15'd0),.fine_x(3'd0),
   .pattern_mode(3'd0),.display_mask(mask),.palette(192'd0),.scroll_access(1'b0),
   .left_ink(ink),.non_backdrop(nonbg),.row_commit(1'b0),.query(1'b0),.row_needs_patch(needs));
 task trial(input int pos,input [7:0] mode,input bit want_patch);
   reset=1;dot=0;ce=0;start=0;color=0;mask=mode;@(negedge clk);
   reset=0;start=1;@(negedge clk);start=0;
   for(int d=1;d<=257;d++)begin
     dot=d;ce=1;@(negedge clk);ce=0;dot=d+1;color=(d-1==pos)?6'd3:0;@(negedge clk);
   end
   if(needs!==want_patch)$fatal(1,"x=%d mask=%h patch=%b",pos,mode,needs);
 endtask
 initial begin
   trial(-1,8'h06,0);trial(50,8'h06,1);trial(0,8'h1c,1);trial(7,8'h1c,1);
   trial(8,8'h1c,0);trial(255,8'h1c,0);trial(-1,8'h1a,1);
   $display("PASS backdrop, asymmetric window x=0,7,8,255 and reverse clipping");$finish;
 end
endmodule
