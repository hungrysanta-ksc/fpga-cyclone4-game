// SPDX-License-Identifier: MIT
// Unmodified T65, APU/DMC, PPU, mapper and memory service from the placed
// board. A short, locally generated PRG guarantees ongoing DMC fetches.
 reg [7:0] prg[0:262143];
 wire [24:0] cpumem_addr;
 wire [21:0] ppumem_addr,game148_hint_physical;
 wire [7:0] cpumem_din,ppumem_din,cpumem_dout,ppumem_dout,external_cpu_data,external_ppu_data;
 wire cpumem_read,cpumem_write,ppumem_read,ppumem_write,init_done;
 wire [8:0] scanline,cycle;
 wire native_fill_slot,rom_cpu_address_valid,rom_ppu_address_valid,rom_cpu_sample;
 wire game147_prefetch_hint,game160_restart_hint,rom_cpu_valid,rom_ppu_valid;
 wire tap_ce,native_bg_low,native_obj_valid,native_obj_low;
 wire core_safe,core_request,rom_fault;
 wire [21:0] core_address;
 wire [15:0] planes;
 wire [3:0] cause;
 wire boot=reset || !init_done || cycles<8300;
 wire go=tap_ce && scanline==7 && cycle==257 && !boot;
 wire endcap=tap_ce && scanline==232 && cycle==1;
 wire sample=tap_ce && (native_bg_low || (native_obj_valid && native_obj_low)) &&
              !ppumem_addr[3] && ppumem_read && rom_ppu_valid && ppumem_addr[21:18]==4'h8;
 wire eligible=native_fill_slot;
 wire dmc=console.core.apu_dma_request, dma=console.core.dma_aout_enable;
 wire [7:0] native_display_mask;
 nes_probe console(.clk(clk),.reset_nes(boot),.cold_reset(boot),.request_pause(1'b0),
  .request_save(1'b0),.request_load(1'b0),.stream_done(1'b0),.state_rdata(8'd0),.stream_read(64'd0),
  .native_oam_address(8'd0),.chr_32k(1'b0),.joypad1_data(5'd0),.joypad2_data(5'd0),
  .cart_ppu_ready(rom_ppu_valid),.cart_cpu_ready(rom_cpu_valid),.*);
 nes_checkpoint_memory #(.CHR_RAM(0)) local_memory(.clk(clk),.reset(reset),
  .paused(1'b0),.chr_scan_address(13'd0),.native_nt_address(11'd0),
  .state_read(1'b0),.state_write(1'b0),.state_address(25'd0),.state_wdata(8'd0),.*);
 nes_rom_early service(.clk(clk),.reset(boot),.native_core_safe(core_safe),
  .sample_pair(planes),.chr_plane1(bg_word),.cpu_address_valid(rom_cpu_address_valid),
  .ppu_address_valid(rom_ppu_address_valid),.cpu_sample(rom_cpu_sample),.ppu_sample(tap_ce && ppumem_read),
  .ppu_prefetch_valid(game147_prefetch_hint && (game160_restart_hint || rom_ppu_valid ||
                     (ppumem_addr>=22'h3a0000 && ppumem_addr<22'h3a0800))),
  .ppu_prefetch_address(game148_hint_physical),.cpu_data(external_cpu_data),.ppu_data(external_ppu_data),
  .cpu_valid(rom_cpu_valid),.ppu_valid(rom_ppu_valid),.rom_ready(core_ready),
  .rom_request(core_request),.rom_address(core_address),.rom_response(core_response),
  .rom_error(core_error),.rom_response_address(core_response_address),.rom_data(core_data),
  .error_code(cause),.fault(rom_fault),.*);

 bit [7:0] masks[0:8191];
 integer cpu_reads=0,ppu_reads=0,dmc_reads=0,hits=0,filled=0,denied=0,completed=0;
 integer earliest=-1,final_time=-1;
 reg sealed_now;
 always @(posedge clk)if(!boot)begin
   if((scanline==7 && cycle==257) || (cycle==0 && tap_ce && scanline%64==0))
     $display("BEAM1222 %d %d %d %b %b %h %h %d %d",cycles,scanline,cycle,tap_ce,go,native_display_mask,console.core.cpu_addr,cpu_reads,dmc_reads);
   if(cycles>380000 && $isunknown(console.core.sprite_wait))
     $fatal(1,"unknown wait %d %d %h %h %b %b",scanline,cycle,cpumem_addr,ppumem_addr,rom_cpu_valid,rom_ppu_valid);
   if(rom_fault)$fatal(1,"service %d at %d/%d",cause,scanline,cycle);
   if(rom_cpu_sample && cpumem_addr<25'h40000)begin
     if(!rom_cpu_valid || external_cpu_data!==prg[cpumem_addr[17:0]])$fatal(1,"cpu data %h",cpumem_addr);
     cpu_reads++;
     if(dma)dmc_reads++;
   end
   if(sample && live && !sealed_now)begin
     if(planes!=={chr[ppumem_addr[16:0]+8],chr[ppumem_addr[16:0]]})$fatal(1,"PPU pair");
     masks[ppumem_addr[16:4]][ppumem_addr[2:0]]=1;
     ppu_reads++;
   end
   if(dut.source.cache_reply)hits++;
   if(dut.source.shared_req && (dma||dmc||core_request))denied++;
   if(dut.source.shared_req && dut.source.shared_ready)begin
     if(!core_safe || core_request || !eligible || dma || dmc || scanline<240 || scanline>=260)
        $fatal(1,"grant");
     earliest=tick;filled++;
     $display("GRANT1222 %d %d %d %d",scanline,cycle,tick,dut.cursor);
   end
   if(dut.pending && (ready || retire || covered))$fatal(1,"partial");
   if(dut.patch)begin
     if(dut.dest>=dut.cursor || dut.tv)$fatal(1,"collision");
     completed++;
   end
 end
