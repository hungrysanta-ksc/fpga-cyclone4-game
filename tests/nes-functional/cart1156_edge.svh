// Recreate the low-plane sample with the prior pair in both CHR slots.
// No injection of ROM reply tags, cache contents or PPU hold outputs.
bit fixed_board,store;
reg [15:0] address;
reg [8:0] beam;
int snap_count;
task automatic test(input int kind);
 int waits,grants,cycles;
 bit sampled;
 @(negedge clk);reset=1;beam=213;store=0;address=16'h5c00;
 repeat(15)@(negedge clk);
 reset=0;
 force core.core.game147_prefetch_hint=0;
 force core.core.multi_mapper.extension.ex_mode=1;
 force core.core.multi_mapper.extension.in_frame=1;
 force core.core.multi_mapper.extension.chr_upper=1;
 force core.core.multi_mapper.extension.tile_cell=0;
 core.core.multi_mapper.extension.exram[0]=8'he1;
 force core.core.ppu.vram_a_byte=3;
 force core.core.ppu.vram_pins=3;
 force core.core.ppu.vram=15'h3000;
 force core.core.ppu.bg_name_table=0;
 force core.core.ppu.bg_patt1=1;force core.core.ppu.bg_patt=1;
 force core.core.ppu.sprite_load_en=0;force core.core.ppu.is_rendering_d=1;
 force core.core.ppu.is_rendering=1;force core.core.ppu.re_sr=7;
 force core.core.ppu.read_2007_delayed=0;force core.core.ppu.write_2007_delayed=0;
 force core.core.mapper_sprite_fetch=0;
 force core.core.ppumem_read=0;
 force core.core.rom_ppu_address_valid=0;
 repeat(16)@(negedge clk);
 force core.core.rom_ppu_address_valid=1;
 force core.core.ppumem_addr=22'h261003;
 repeat(13)@(negedge clk);
 force core.core.ppumem_addr=22'h26100b;
 repeat(13)@(negedge clk);
 if(!ppu_valid || service.busy || service_fault)$fatal(1,"cache warmup");
 release core.core.game147_prefetch_hint; release core.core.ppumem_addr;release core.core.ppumem_read;release core.core.rom_ppu_address_valid;
 core.core.div_ppu=1; core.core.div_cpu=9;beam=214;
 if(kind==1)address=16'h5c01;
 store=(kind!=2);sampled=0;waits=0;grants=0;
 if(kind==3)force mem_ready=0;
 for(cycles=0;cycles<28 && !sampled;cycles++)begin
  #1;
  if(kind==0)$display("EDGE tick=%d pa=%h valid=%b ce=%b write=%b hold=%b grant=%b reply=%b",cycles,pa,ppu_valid,ce,core.core.cart_ce,core.core.sprite_wait,core_req,core_reply);
  if(core_req && core_key==22'h262003)grants++;
  if(core.core.sprite_wait)begin
    if(ce || core.core.cart_ce || core.core.cpu_ce)$fatal(1,"repeated CE");
    waits++;
    if(kind==4 && waits==2)begin
      @(negedge clk);reset=1;repeat(15)@(negedge clk);
      if(service.busy || service_fault || arb_fault || core.core.wait_rom.waited)$fatal(1,"STOP");
      $display("PASS STOP on new page");return;
    end
  end
  if(ce)begin
   sampled=1;
   if(!pr || pa!==((kind==1 || kind==2)?22'h261003:22'h262003))$fatal(1,"demand %h",pa);
   $display("SNAP %016h %016h kind=%d waits=%d",service.fault_context,core.ppu_fault_state154,kind,waits);
   if(!fixed_board && kind==0 && service.fault_trigger && service.fault_context===64'hb202cc2016262003 && core.ppu_fault_state154===64'h01b5a800400c0c0e)snap_count++;
   if(ppu_valid && ppu_rom_data!==pattern[pa[18:0]])$fatal(1,"wrong byte");
  end
  @(negedge clk);
 end
 if(kind==3)release mem_ready;
 if(!sampled || arb_fault)$fatal;
 if(kind==3 || (!fixed_board && kind==0))begin
  if(!service_fault || code!=2 || (fixed_board && waits!=15))$fatal(1,"deadline");
 end else if(service_fault || grants!=(kind==0) || (kind==2 && waits))$fatal(1,"service");
endtask
initial begin
 fixed_board=$test$plusargs("fixed");
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 force core_reset=reset;force boot_hold=0;
 force core.core.reset_noSS=reset;force core.core.reset=reset;
 force core.core.corepause_active=0;force core.core.freeze_clocks=0;
 force core.core.skip_ppu_cycle=0;force core.core.mr_int=0;
 force core.core.prg_write=store;force core.core.prg_addr=address;force core.core.prg_din=8'he2;
 force core.core.cpumem_addr=25'h380000;force core.core.cpumem_read=0;
 force core.core.rom_cpu_address_valid=0;force core.core.rom_cpu_sample=0;force sleeping=0;
 force core.core.ppu.scanline=3;force core.core.ppu.cycle=beam;
 force core.core.multi_mapper.Savestate_MAPRAMactive=0;
 test(0);test(1);test(2);
 if(fixed_board)begin test(3);test(4);test(0);end
 else if(snap_count!=1)$fatal(1,"STOP signature");
 $display("PASS background ROM deadline matrix snap_count=%d",snap_count);$finish;
end
