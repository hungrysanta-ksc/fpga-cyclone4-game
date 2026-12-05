// Isolate the recorded dot 278 window. Only the CPU/PPU stimulus is driven.
// Actual mapper, divider, tag checks, arbiter and asynchronous PSRAM pins run.
reg [21:0] demand_at_sample;
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 force core.rom_cpu_sample=0;force cr=0;force core.rom_cpu_address_valid=0;
 force core.game147_prefetch_hint=0;force core.native_fill_slot=0;
 force core.rom_ppu_address_valid=0;
 force core.core.chr_read=0;
 repeat(8)@(negedge clk);reset=0;wait(init_done);wait(!core.core.reset_noSS && !core.core.multi_mapper.reset);repeat(16)@(negedge clk);
 @(negedge clk);
 force core.core.cycle=278;force core.core.div_cpu=7;force core.core.div_ppu=2;
 force core.core.mw_int=1;force core.core.multi_mapper.prg_ain=16'h8001;
 force core.core.multi_mapper.prg_din=8'h26;force core.core.multi_mapper.mapper.bank_select=1;
 force core.core.multi_mapper.mapper.chr_a12_invert=1;force core.core.multi_mapper.mapper.chr_bank_1=8'h32;
 force core.core.sprite_preview699=!ce;force core.core.sprite_high703=0;
 force core.core.chr_addr=14'h1fff;force core.core.chr_read=1;
 wait(core_req);#1;
 $display("PREVIEW ce=%b preview=%b write=%b mapper_enable=%b input=%h selector=%d din=%h previewaddr=%h demand=%h",ce,core.core.sprite_preview699,core.core.multi_mapper.mapper.preview158,core.core.multi_mapper.mapper.enable,core.core.multi_mapper.mapper.prg_ain,core.core.multi_mapper.mapper.bank_select,core.core.multi_mapper.mapper.prg_din,core.core.mapper_preview703,pa);
 if(core_key!==HIGH_KEY)$fatal(1,"first mapper CHR key %h expected %h",core_key,HIGH_KEY);
 @(posedge clk);@(negedge clk);
 force core.core.chr_addr=14'h1ff7;force core.core.div_ppu=3;
 #1;release core.core.div_ppu;
 wait(ce);#1;
 demand_at_sample=pa;
 if(pa!==22'h2197f7)$fatal(1,"sampled key %h",pa);
 if(EXPECT_GOOD)begin
   if(!ppu_valid || ppu_rom_data!==pattern[18'h197f7])$fatal(1,"stale sample");
 end else if(ppu_valid || service.pending_address!==22'h209fff)$fatal(1,"old request");
 @(posedge clk);@(negedge clk);
 if(EXPECT_GOOD ? service_fault : (!service_fault || code!=2))$fatal(1,"fault=%b code=%d",service_fault,code);
 $display("PASS slot edge good=%0d first=%h demand=%h fault=%b code=%0d",EXPECT_GOOD,HIGH_KEY,demand_at_sample,service_fault,code);
 $finish;
end
initial begin repeat(100000)@(posedge clk);$fatal(1,"edge timeout");end
