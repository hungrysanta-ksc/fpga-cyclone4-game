// Feed the 1105 and 1106 capture paths identical live PPU samples including
// the settled pixel on the following core tick and the actual intervening gaps.
integer pins_fd, pin_cycles=0;
bit recording=0, complete=0, delayed_ce=0;
reg [351:0] sample1106;
initial pins_fd=$fopen("pins.txt","w");
always @(posedge clk) begin
 if(tracking && !complete && core.tap_ce && core.scanline==7 && core.cycle==256)
   recording=1;
 if(recording)begin
   pin_cycles++;
   if(delayed_ce)begin
     $fdisplay(pins_fd,"%d %h %h %h %h",pin_cycles,sample1106,core.scanline,core.cycle,core.color);
     pin_cycles=0;
     if(core.scanline==234)begin
       recording=0;complete=1;$fclose(pins_fd);
     end
   end
   delayed_ce=core.tap_ce;
   if(core.tap_ce)sample1106={core.scanline,core.cycle,core.color,core.emphasis,
     core.native_bg_low,core.native_bg_high,core.native_obj_low,core.native_obj_high,
     core.native_obj_valid,core.native_extra_sprites,core.tap_attribute,core.native_obj_attribute,
     core.native_obj_x,pr,ppu_valid,core.native_chr_logical,pa,core.native_scroll_v,
     core.native_scroll_t,core.native_fine_x,core.native_pattern_mode,core.native_display_mask,
     core.native_palette,core.native_scroll_access};
 end
end
