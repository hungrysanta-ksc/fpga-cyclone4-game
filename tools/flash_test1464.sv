// SPDX-License-Identifier: MIT
module flash_test;
 bit clk,reset=1,tap_ce,capture_begin611;
 bit [8:0] cycle,scanline;
 bit [7:0] native_display_mask;
 bit release_packet,end_packet,row_commit,query;
 bit [4:0] q;
 bit [7:0] row;
 wire [55:0] data;
 wire hit,valid;
 wire [7:0] errors;
 localparam [255:0] src=256'h@PALETTE@;
 wire [191:0] palette;
 for(genvar j=0;j<32;j++)assign palette[j*6+:6]=src[j*8+:6];
 always #5 clk=!clk;
 task tick;@(negedge clk);endtask
 @FILTER@
 nes_native_raster181 raster(.clk(clk),.reset(reset),.release_packet(release_packet),
  .begin_packet(capture_begin611),.end_packet(end_packet),.ppu_ce(tap_ce),.source_fault(1'b0),
  .scanline(scanline),.dot(cycle),.scroll_v('0),.scroll_t('0),.fine_x('0),.pattern_mode('0),
  .display_mask(mask1464),.palette(palette),.scroll_access(1'b0),.non_backdrop(1'b1),
  .row_commit(row_commit),.row_patched(1'b0),.committed_row(row),.row_slot('0),
  .query(query),.query_palette(1'b1),.query_row('0),.query_bank('0),.query_color(q),
  .hit(hit),.valid(valid),.errors(errors),.data(data));
 task show(input bit gray,input bit cap);
  scanline=7;cycle=257;native_display_mask=8'h1e|gray;tap_ce=1;capture_begin611=cap;
  tick();capture_begin611=0;
  if(cap)begin
   for(integer y=0;y<224;y++)begin
    scanline=8+y;cycle=1;row=y;tap_ce=1;tick();tap_ce=0;cycle=258;
    repeat(38)tick();row_commit=1;tick();row_commit=0;
    repeat(34)tick();
   end
   end_packet=1;tick();end_packet=0;
   if(!valid || errors)$fatal(1,"raster errors %h",errors);
   for(integer j=0;j<32;j++)begin
    query=1;q=j;tick();
    if(!hit || data!==(src[j*8+:8] & (mask1464[0]?8'h30:8'h3f)))$fatal(1,"palette %d %h",j,data);
   end
   query=0;release_packet=1;tick();release_packet=0;
  end
 endtask
 integer flips,seen;
 bit prev,g,take;
 initial begin
  for(integer stride=1;stride<=4;stride++)for(integer phase=0;phase<stride;phase++)begin
   reset=1;tick();reset=0;flips=0;seen=0;
   for(integer i=0;i<70;i++)begin
    g=i>=4 && i<68 && !(i%2);
    take=i%stride==phase;
    show(g,take);
    if(take && i>=4 && i<68)begin
     if(seen && prev!=mask1464[0])flips++;
     seen++;prev=mask1464[0];
    end
    if((i<4 || i>=68 || stride==1) && mask1464[0]!=g)$fatal(1,"static or full rate");
   end
   if(@OLD@ && stride==2 && flips!=0)$fatal(1,"old pattern");
   if(!@OLD@ && flips!=seen-1)$fatal(1,"stuck %d %d %d",stride,phase,flips);
   $display("PASS stride=%0d phase=%0d flips=%0d seen=%0d",stride,phase,flips,seen);
  end
  repeat(5)begin show(1,1);if(!mask1464[0])$fatal(1,"stable grayscale");end
  show(0,1);if(mask1464[0])$fatal(1,"exit");
  $finish;
 end
endmodule
