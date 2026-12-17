// SPDX-License-Identifier: MIT
 wire [5:0] color;
 wire [2:0] emphasis,native_fine_x,native_pattern_mode;
 wire [1:0] tap_attribute;
 wire native_bg_high,native_obj_high,native_extra_sprites,native_scroll_access;
 wire [7:0] native_obj_attribute,native_obj_x;
 wire [14:0] native_scroll_v,native_scroll_t;
 wire [13:0] native_chr_logical;
 wire [191:0] native_palette;
 bit playing,read_pad;
 wire [1:0] joypad_clock;
 wire [2:0] joypad_out;
 reg [7:0] pad=8'h83;
 always @(posedge clk)begin
   read_pad<=joypad_clock[0];
   if(joypad_out[0])pad<=8'h83;
   else if(read_pad && !joypad_clock[0])pad<={1'b1,pad[7:1]};
 end
 `define EV console.core.ppu.spriteeval
 always @(posedge clk)begin
   if(playing && `EV.oam_cpu_write && `EV.oam_read_addr[7:3]==5)
     $fdisplay(logfd,"J %d %d %h %h %h",scanline,cycle,`EV.oam_read_addr,`EV.write_mask,`EV.oam_din);
   if(playing && tap_ce && $isunknown(`EV.eval_count))$fatal(1,"unknown OAM evaluation");
   if(playing && tap_ce && scanline==82)
     $fdisplay(logfd,"K %d %h %h %h %h %h %b %b %b %h %h",cycle,`EV.oam_read_addr,`EV.primary_main,`EV.oam_dbus,`EV.oam_secondary_addr,`EV.secondary_q,`EV.temp_load,native_obj_low,native_obj_valid,native_obj_x,ppumem_addr);
 end
 `undef EV
 wire omit=ppumem_addr==22'h2190c0 || ppumem_addr==22'h2190c1;
 wire active,begin_frame,owned,valid,initialized,release_source;
 wire [15:0] generation,ref_gen;
 wire [24:0] errors;
 wire [7:0] patch_errors,row_count,object_count,exception_count;
 wire [5:0] group_count,palette_count;
 wire hreq,hwe,ref_wait,ref_live;
 wire [31:0] ref_word;
 wire [12:0] haddr;
 wire [7:0] hdata;
 reg [7:0] history[0:8191];
 always @(posedge clk)if(hreq && hwe)history[haddr]<=hdata;
 nes_native_frame201 frame(.clk(clk),.reset(boot),.release_request(owned),
   .release_frame(release_source),.ppu_ce(tap_ce && playing),.rom_fault(rom_fault),
   .scanline(scanline),.dot(cycle),.color(color),.emphasis(emphasis),
   .bg_low(native_bg_low),.bg_high(native_bg_high),.obj_low(native_obj_low),
   .obj_high(native_obj_high),.obj_valid(native_obj_valid),.extra_sprites(native_extra_sprites),
   .bg_attribute(tap_attribute),.obj_attribute(native_obj_attribute),.obj_x(native_obj_x),
   .ppu_read(ppumem_read),.ppu_valid(rom_ppu_valid),.logical_address(native_chr_logical),
   .physical_address(ppumem_addr),.scroll_v(native_scroll_v),.scroll_t(native_scroll_t),
   .fine_x(native_fine_x),.pattern_mode(native_pattern_mode),.display_mask(native_display_mask),
   .palette(native_palette),.scroll_access(native_scroll_access),.query(1'b0),.query_kind(3'd0),
   .query_index(14'd0),.query_generation(16'd0),.capture_begin(begin_frame),
   .owned(owned),.geometry_valid(valid),.initialized(initialized),.active(active),.generation(generation),
   .errors(errors),.patch_errors(patch_errors),.row_count(row_count),.object_count(object_count),
   .exception_count(exception_count),.group_count(group_count),.palette_count(palette_count),
   .cart_addr(24'd0),.cart_in(8'd0),.cart_rd(1'b1),.cart_wr(1'b1),.cart_stop(stop),
   .tile_covered(covered),.ref_req(req),.ref_idx(idx),.ref_wait(ref_wait),.ref_live(ref_live),
   .ref_gen(ref_gen),.ref_word(ref_word),.hreq(hreq),.hwe(hwe),.haddr(haddr),.hdata(hdata),
   .hdone(hreq),.hrdata(history[haddr]));
 integer oam_reads=0,game_dmc=0,game_prg=0,begin_t=-1,end_t=-1,freed=-1,latest=-1;
 integer logfd;
 always @(posedge clk)begin
   if(playing && console.core.cpu_ce && console.core.mw_int)
     $fdisplay(logfd,"I %d %d %h %h",scanline,cycle,console.core.addr,console.core.dbus);
   if(frame.cart.map_put)
     $fdisplay(logfd,"M %d %d %d %d",tick,frame.cart.word_at,frame.cart.value,frame.cart.tag);
   if(frame.cart.journal.rejected)
     $display("REJECT1223 %b %b %b %b %b %b %d %d %d %d %d %h",frame.cart.journal.bad_row,frame.cart.journal.checker_fault,frame.cart.journal.overflow,frame.cart.journal.seal,frame.cart.journal.map_put,frame.cart.journal.cold,frame.cart.journal.tail,frame.cart.journal.pos,frame.cart.journal.rows_ready,frame.cart.journal.x,frame.cart.word_at,frame.cart.value);
   if(playing && (frame.cart_fault || frame.cart.reject || frame.cart.failed || dut.batch_fault))
     $fatal(1,"capture fault %d %d %b %b %b %b %b %h %h %d",scanline,cycle,frame.cart_fault,frame.cart.reject,frame.cart.failed,dut.batch_fault,frame.cart.journal.rejected,errors,patch_errors,frame.cart.slots.state);
   if(playing && tap_ce && cycle==1 && scanline%32==0)
     $display("LINE1223 %d %d %h %h",cycles,scanline,console.core.cpu_addr,native_display_mask);
   if(playing && rom_cpu_sample && cpumem_addr<25'h40000)begin
     game_prg++;
     if(dma)game_dmc++;
   end
   if(playing && dma && console.core.dma_aout<16'h800 && console.core.cpu_ce) oam_reads++;
   if(playing && console.core.cpu_ce && dma && console.core.dma_aout>=16'h8000)
     $fdisplay(logfd,"A %d %d %h",scanline,cycle,console.core.dma_aout);
   if(begin_frame)begin_t=cycles;
   if(active && sample)$fdisplay(logfd,"P %d %h",cycles-begin_t,ppumem_addr);
   if(owned && end_t<0)begin
     end_t=cycles;
     $display("OWN1223 %d %b %h %h %d %d %d %d %d",cycles-begin_t,valid,errors,patch_errors,row_count,object_count,exception_count,group_count,palette_count);
   end
   if(release_source && freed<0)freed=cycles;
   if(dut.source.reserve)$display("MISS1223 %d %h",tick,dut.source.tile_address);
   if(dut.pv && dut.tile_plan_ready)begin
     $fdisplay(logfd,"W %d %h",tick,{dut.pk[0],dut.slot[7:0],dut.tag[12:0],dut.mask});
     count=count+1;
   end
   if(tap_ce && scanline>=232 && playing && begin_t>=0)
     $fdisplay(logfd,"B %d %d %d %h",tick,scanline,cycle,console.core.cpu_addr);
 end
