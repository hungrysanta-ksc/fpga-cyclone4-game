// SPDX-License-Identifier: MIT
module test1465;
 bit clk,reset=1,tap_ce,release_frame,query;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask;
 bit [13:0] index;
 bit [2:0] kind;
 wire initialized,owned,valid,capture_begin611,hit;
 wire [15:0] generation;
 wire [24:0] errors;
 wire [7:0] rows,patch_errors;
 wire [5:0] groups;
 wire [2:0] patches;
 wire [63:0] data;
 always #5 clk=!clk;
 task tick;@(negedge clk);endtask
 @FILTER@
 wire ppu_ce=tap_ce && (scanline!=7 || cycle!=257 || !defer1465);
 bit [5:0] color;
 nes_native_frame201 dut(@BLANK@
  .clk(clk),.reset(reset),.release_frame(release_frame),.snapshot_conflict(1'b0),
  .ppu_ce(ppu_ce),.rom_fault(1'b0),.scanline(scanline),.dot(cycle),.color(color),.emphasis('0),
  .bg_low(1'b0),.bg_high(1'b0),.obj_low(1'b0),.obj_high(1'b0),.obj_valid(1'b0),.extra_sprites(1'b0),
  .bg_attribute('0),.obj_attribute('0),.obj_x('0),.ppu_read(1'b0),.ppu_valid(1'b0),
  .logical_address('0),.physical_address('0),.scroll_v('0),.scroll_t('0),.fine_x('0),.pattern_mode('0),
  .display_mask(native_display_mask),.palette({32{6'h0f}}),.scroll_access(1'b0),
  .query(query),.query_kind(kind),.query_index(index),.query_generation(generation),
  .capture_begin(capture_begin611),.owned(owned),.geometry_valid(valid),.initialized(initialized),
  .generation(generation),.errors(errors),.row_count(rows),.group_count(groups),.patch_count(patches),
  .patch_errors(patch_errors),.hit(hit),.data(data));
 task automatic blank(input byte mask,input bit inject,input bit good);
  reset=1;tap_ce=0;tick();reset=0;native_display_mask=mask;color=15;
  repeat(16400)tick();
  if(!initialized)$fatal(1,"scrub");
  for(integer y=7;y<=232;y++)for(integer x=0;x<341;x++)begin
   scanline=y;cycle=x;tap_ce=1;color=inject && x==64?1:15;
   tick();
  end
  tap_ce=0;repeat(40)tick();
  if(!owned || valid!==good)$fatal(1,"mask=%h owned=%b valid=%b errors=%h patch=%h",mask,owned,valid,errors,patch_errors);
  if(good)begin
   if(groups!=1 || rows!=224 || errors || patches)$fatal(1,"geometry");
   for(integer i=0;i<258;i++)begin
    query=1;
    if(i<224)begin kind=4;index=i;end
    else if(i==257)begin kind=5;index=0;end
    else begin kind=0;index=i-224;end
    tick();
    if(!hit || data!==(i==257?64'd15:64'd0))$fatal(1,"backdrop %d %h hit=%b",i,data,hit);
   end
  end
  query=0;release_frame=1;tick();release_frame=0;
  if(owned || valid || hit)$fatal(1,"release");
  $display("PASS blank mask=%h nonbackdrop=%d valid=%d",mask,inject,good);
 endtask
 initial begin
  blank(0,0,1);blank(6,0,!@OLD@);blank(6,1,0);
  if(!@OLD@)begin blank(2,0,1);blank(4,0,1);end
  $finish;
 end
endmodule
