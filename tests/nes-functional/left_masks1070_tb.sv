`timescale 1ns/1ps
module left_masks1070_tb;
 reg clk=0, reset=1, ce=0, start=0;
 reg [8:0] dot=0,y=0;reg [7:0] mask; bit split=0;
 always #5 clk=!clk;
 wire nonbg,needs,commit,patched,finish,owned,valid;
 wire [7:0] row,errors;
 wire [2:0] slot,count;
 nes_patch_capture181 pixels(.clk(clk),.reset(reset),.release_frame(1'b0),.begin_frame(start),
   .source_fault(1'b0),.ppu_ce(ce),.generation_in(16'd1),.scanline(y),.dot(dot),
   .color(dot[4]?6'd3:6'd0),.emphasis(3'd0),.backdrop(6'd0),.non_backdrop(nonbg),
   .need_patch(needs),.query(1'b0),.owned(owned),.valid(valid),.errors(errors),.count(count),
   .row_commit(commit),.row_patched(patched),.committed_row(row),.row_slot(slot),.row_finish(finish));
 nes_native_raster181 raster(.clk(clk),.reset(reset),.release_packet(1'b0),.begin_packet(start),
   .end_packet(1'b0),.ppu_ce(ce),.source_fault(1'b0),.scanline(y),.dot(dot),
   .scroll_v(15'd0),.scroll_t(15'd0),.fine_x(3'd0),.pattern_mode(3'd0),
   .display_mask(mask),.palette(192'd0),.scroll_access(1'b0),.non_backdrop(nonbg),
   .row_commit(commit),.row_patched(patched),.committed_row(row),.row_slot(slot),.query(1'b0),.row_needs_patch(needs));
 integer patched_lines=0;
 always @(posedge clk) if(commit && patched)patched_lines++;
 task trial(input [7:0] mode,input integer expected);
   reset=1;ce=0;dot=0;y=0;start=0; mask=mode;@(negedge clk);
   reset=0;start=1;@(negedge clk);start=0;patched_lines=0;
   for(int line=8;line<=232;line++)begin
     y=line;
     for(int d=0;d<=(line==232?1:258);d++)begin
       mask=(split && line==80 && d>=128)?(mode^8'h04):mode;
       dot=d;ce=1;@(negedge clk);ce=0;dot=d+1;@(negedge clk);
     end
   end
   repeat(3)@(negedge clk);
   if(!owned || patched_lines!=expected || valid!==1 ||
       errors!==0 || count!==expected) $fatal(1,"mask=%h patched=%d valid=%b errors=%h count=%d",mask,patched_lines,valid,errors,count);
   for(int i=0;i<224;i++) if((split && (i==72 || i==73)) ? raster.rows[i][49]!==1'b1 :
       (raster.rows[i][49]!==1'b0 || raster.rows[i][40:36]!==mask[4:0]))
      $fatal(1,"descriptor row %d got %h expected %h",i,raster.rows[i][40:36],mask);
   $display("PASS mask=%h rows=%0d slots=%0d valid=%b errors=%h",mask,patched_lines,count,valid,errors);
 endtask
 initial begin
   trial(8'h18,0);trial(8'h1a,0);trial(8'h1c,0);trial(8'h1e,0);
   // The raw collector samples the prior row verdict at the following row start.
   split=1;trial(8'h1a,2);
   $display("PASS mid-line OBJ window change retained boundary and following row");
   $display("PASS all four stable left-edge settings");$finish;
 end
endmodule
