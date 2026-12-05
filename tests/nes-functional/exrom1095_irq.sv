// SPDX-License-Identifier: MIT
// Run the board T65 and PPU. A short setup program re-creates the mapper
// snapshot and enables rendering. The IRQ vector and handler use game bytes.
`timescale 1ns/1ps
module exrom1095_irq;
 bit clk,reset=1,entered;
 always #5 clk=~clk;
 wire [24:0] ca;
 wire [21:0] pa;
 wire [7:0] cd,pd;
 wire cw,pw;
 wire [8:0] line_no,dot;
 reg [7:0] prg[0:1048575],pattern[0:1048575],ram[0:2047],workram[0:8191],boot[0:2047];
 bit [7:0] nt[0:2047];
 wire [15:0] a=core.core.prg_addr;
 wire [7:0] value=core.core.internal_data_bus;
 wire [7:0] cq= a<8192?ram[a[10:0]] : a[15:13]==3?workram[a[12:0]]:
   !entered && a==16'hfffc ? 8'h00 : !entered && a==16'hfffd ? 8'h80 :
   !entered && a[15:11]==5'h10 ? boot[a[10:0]] : prg[ca[19:0]];
 nes_probe core(.clk,.cold_reset(reset),.reset_nes(reset),.cart_cpu_ready(1'b1),.cart_ppu_ready(1'b1),
   .request_pause(1'b0),.request_save(1'b0),.request_load(1'b0),.state_push(1'b0),.state_byte(8'b0),
   .stream_read(64'b0),.stream_done(1'b0),.state_rdata(8'b0),
   .cpumem_addr(ca),.cpumem_write(cw),.cpumem_dout(cd),.cpumem_din(cq),
   .ppumem_addr(pa),.ppumem_write(pw),.ppumem_dout(pd),
   .ppumem_din(pa[21:20]==2?pattern[pa[19:0]]:nt[pa[10:0]]),
   .native_oam_address(8'b0),.chr_32k(1'b0),.joypad1_data(5'd0),.joypad2_data(5'd0),.cycle(dot),.scanline(line_no));
 integer ticks=0,rise=-1,vector=-1,sample=-1,lo=-1,hi=-1,read=-1,first=-1,fd,wa,wv,expected,n=0;
 bit irq_q,done;
`ifdef CAPTURE1096
 wire owned,geometry;
 wire [24:0] errors;
 int fetches=0;
 nes_native_frame201 frame(.clk,.reset,.snapshot_conflict(1'b0),.release_frame(1'b0),.rom_fault(1'b0),
   .ppu_ce(core.tap_ce),.scanline(line_no),.dot(dot),.color(core.color),.emphasis(core.emphasis),
   .bg_low(core.native_bg_low),.bg_high(core.native_bg_high),.obj_low(core.native_obj_low),
   .obj_high(core.native_obj_high),.obj_valid(core.native_obj_valid),.extra_sprites(core.native_extra_sprites),
   .bg_attribute(core.tap_attribute),.obj_attribute(core.native_obj_attribute),.obj_x(core.native_obj_x),
   .ppu_read(core.ppumem_read),.ppu_valid(pa[21:20]==2),.physical_address(pa),.logical_address(core.native_chr_logical),
   .scroll_v(core.native_scroll_v),.scroll_t(core.native_scroll_t),.fine_x(core.native_fine_x),
   .pattern_mode(core.native_pattern_mode),.display_mask(core.native_display_mask),
   .palette(core.native_palette),.scroll_access(core.native_scroll_access),
   .query(1'b0),.query_kind(3'b0),.query_index(14'b0),.query_generation(16'b0),
   .owned,.geometry_valid(geometry),.errors);
 always @(posedge clk)if(!reset && core.tap_ce && pa[21:20]==2 && core.ppumem_read)fetches++;
`endif
 always @(posedge clk)if(!reset)begin
   ticks++;
   if(pw)nt[pa[10:0]]<=pd;
   if(cw && a<8192)ram[a[10:0]]<=cd;
   if(cw && a[15:13]==3)workram[a[12:0]]<=cd;
   irq_q<=core.core.mapper_irq;
   if(core.core.mapper_irq&&!irq_q&&rise<0)begin
     rise=ticks;$display("IRQ line=%d dot=%d tick=%0d",line_no,dot,ticks);
   end
   if(core.core.cart_ce && core.core.prg_read && a==16'h5204 && entered && sample<0)begin
     sample=ticks;first=core.core.prg_dout_mapper;
     $display("CART status=%02h tick=%0d",first,ticks);
   end
   if(core.core.cpu_ce && core.core.cpu_rnw)begin
     if(a==16'hfffe && !entered)begin
       if(rise<0)$fatal(1,"early vector");
       entered<=1;vector=ticks;lo=value;
     end
     if(a==16'hffff && entered && hi<0)begin
       hi=value;if({value,lo[7:0]}!==expected[15:0])$fatal(1,"vector %h %h",value,lo);
     end
     if(a==16'h5204 && entered && read<0)begin
       read=ticks;
       $display("CPU status=%02h tick=%0d vector=%h",value,ticks,expected[15:0]);
       if(sample<0||first!=='hc0||core.core.mapper_irq||read-sample!=2)$fatal(1,"IRQ timing");
       if($test$plusargs("old"))begin
         if(value!==8'h40)$fatal(1,"unexpected baseline");
         $display("PASS old lost pending");$finish;
       end
       if(value!==8'hc0)$fatal(1,"late clear");
     end
   end
   if(!done && entered && core.core.cart_ce && core.core.prg_write && a>='h5100 && a<='h5fff)begin
     if($fscanf(fd,"%h %h",wa,wv)!=2 || wa!=={16'd0,a} || wv!=={24'd0,core.core.prg_din})
       $fatal(1,"write %0d got %h %h expected %h %h",n,a,core.core.prg_din,wa,wv);
     n++;
     if(read>0 && a==16'h5204)done<=1;
   end
   if(done && core.core.cart_ce)begin
`ifdef CAPTURE1096
    if(owned)begin
     $display("CAPTURE errors=%h fetches=%0d groups=%0d objects=%0d",errors,fetches,frame.group_count,frame.object_count);
     if(geometry!==1 || errors!==0 || fetches==0)$fatal(1,"geometry");
`endif
     if($fscanf(fd,"%h %h",wa,wv)!=2)begin
       $display("PASS CPU IRQ rise=%0d vector=%0d sample=%0d read=%0d writes=%0d",rise,vector,sample,read,n);$finish;
     end
     $fatal(1,"write missing");
`ifdef CAPTURE1096
    end
`endif
   end
   if(ticks>850000)$fatal(1,"timeout %h %h rise=%d vector=%d sample=%d line=%d dot=%d",a,value,rise,vector,sample,line_no,dot);
 end
 initial begin
   fd=$fopen("prg.bin","rb");if($fread(prg,fd)!=1048576)$fatal;$fclose(fd);
   fd=$fopen("chr.bin","rb");if($fread(pattern,fd)!=1048576)$fatal;$fclose(fd);
   $readmemh("boot.hex",boot);$readmemh("ram.hex",ram);$readmemh("work.hex",workram);
   fd=$fopen("writes.txt","r");if($fscanf(fd,"%h",expected)!=1)$fatal;
   repeat(8)@(negedge clk);
   $readmemh("ex.hex",core.core.multi_mapper.extension.exram);
   reset=0;
 end
endmodule
