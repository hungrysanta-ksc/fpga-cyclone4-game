// Board NES and PSRAM periods at 22/168 MHz. PSRAM storage is an asynchronous
// byte oracle driven by chip and address pins of the production READ16 reader.
reg memclk=0; always #2.976 memclk=~memclk;
wire [7:0] cpu_rom_data,ppu_rom_data;
wire [21:0] core_key,reply_key,mem_key,physical_tag,psaddr;
wire [7:0] core_byte,mem_byte;
wire cpu_valid,ppu_valid,safe,core_req,core_ready,core_reply,core_error,service_fault;
wire [3:0] code;
wire mem_ready,mem_request,mem_reply,mem_error,ce1,ce2;
wire fill_ready,fill_reply,fill_error,arb_fault;
reg fill_pending=0;reg [13:0] fill_index=0;
wire [21:0] fill_key={4'h8,5'b0,fill_index[12:0]};
wire ram_hit=(pa>=RAM_BASE && pa<RAM_BASE+RAM_SIZE);
nes_rom_early service(.clk(clk),.reset(reset),.native_core_safe(safe),
 .ppu_prefetch_valid(core.game147_prefetch_hint && (core.game160_restart_hint || ppu_valid || (pa>=22'h3a0000 && pa<22'h3a0800))),
 .ppu_prefetch_address(core.game148_hint_physical),.cpu_address_valid(core.rom_cpu_address_valid),
 .ppu_address_valid(core.rom_ppu_address_valid),.cpumem_addr(ca),.cpumem_read(cr),.cpu_sample(core.rom_cpu_sample),
 .ppumem_addr(pa),.ppumem_read(pr),.ppu_sample(ce && pr),.cpu_data(cpu_rom_data),.ppu_data(ppu_rom_data),
 .cpu_valid(cpu_valid),.ppu_valid(ppu_valid),.rom_ready(core_ready),.rom_request(core_req),
 .rom_address(core_key),.rom_response(core_reply),.rom_error(core_error),.rom_response_address(reply_key),
 .rom_data(core_byte),.fault(service_fault),.error_code(code));
nes_native_arbiter165 #(.SOURCE_HOLDS_KEY(1)) arb(
 .clk(clk),.reset(reset),.slot(core.native_fill_slot),.core_safe(safe),
 .core_request(core_req),.core_address(core_key),.core_ready(core_ready),.core_response(core_reply),
 .core_error(core_error),.core_response_address(reply_key),.core_data(core_byte),
 .fill_request(!core_reset && !fill_pending),.fill_abort(1'b0),.fill_address(fill_key),.fill_generation(16'd3),
 .fill_ready(fill_ready),.fill_response(fill_reply),.fill_error(fill_error),
 .mem_ready(mem_ready),.mem_response(mem_reply),.mem_error(mem_error),.mem_data(mem_byte),
 .mem_address(mem_key),.mem_request(mem_request),.mem_response_address(
 physical_tag[21:18]==8?{physical_tag[21:4],physical_tag[0],physical_tag[3:1]}:physical_tag),.fault(arb_fault));
wire [21:0] swizzled=(mem_key[21:18]==8)?{mem_key[21:4],mem_key[2:0],mem_key[3]}:mem_key;
wire [21:0] pin_base={psaddr[19:0],ce1,1'b0};
function automatic [7:0] pin_byte(input [21:0] p);
  if(p[21])return pattern[{p[17:4],p[0],p[3:1]}];
  return prg[p[18:0]];
endfunction
nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) reader(
 .clk(clk),.mem_clk(memclk),.reset(reset),.check_mode(1'b0),.check_request(1'b0),.check_address(22'd0),
 .rom_request(mem_request),.rom_address(swizzled),.rom_ready(mem_ready),.rom_response(mem_reply),
 .rom_error(mem_error),.rom_response_address(physical_tag),.rom_data(mem_byte),
 .psram_address(psaddr),.psram_1ce(ce1),.psram_2ce(ce2),.psram_data({pin_byte(pin_base),pin_byte(pin_base+1'b1)}));
integer cpu_samples=0,ppu_samples=0,ram_samples=0,grants=0,irqs=0;
reg irq_prev=0;
reg [7:0] oam_seed_addr;
always @(posedge clk) if(!core_reset)begin
 if(service_fault || arb_fault)$fatal(1,"ROM deadline code=%d cpu=%h ppu=%h line=%d dot=%d",code,ca,pa,line_no,dot);
 if(core.rom_cpu_sample && ca<524288)begin
   if(!cpu_valid || cpu_rom_data!==prg[ca[18:0]])$fatal(1,"CPU sample %h",ca);
   cpu_samples++;
 end
 if(ce && pr && pa[21:18]==8)begin
   if(ram_hit)ram_samples++;
   else begin
     if(!ppu_valid || ppu_rom_data!==pattern[pa[17:0]])$fatal(1,"CHR sample %h line=%d dot=%d",pa,line_no,dot);
     ppu_samples++;
   end
 end
 if(!fill_pending && fill_ready)begin fill_pending<=1;grants++;end
 if(fill_reply)begin
   if(!fill_pending || fill_error || mem_byte!==pattern[fill_index[12:0]])$fatal(1,"fill");
   fill_pending<=0;fill_index<=fill_index+1'b1;
 end
 irq_prev<=core.core.multi_mapper.irq;
 if(core.core.multi_mapper.irq && !irq_prev)irqs++;
end
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 // The primary OAM M9Ks use power_up_uninitialized. Select one concrete
 // power-on image via their real byte write port before releasing the CPU.
 @(negedge clk);
 force core.core.ppu.spriteeval.Savestate_OAMWrEn=1;
 force core.core.ppu.spriteeval.Savestate_OAMWriteData=8'h00;
 for(integer i=0;i<256;i++)begin
   oam_seed_addr=i;
   force core.core.ppu.spriteeval.Savestate_OAMAddr=oam_seed_addr;
   @(negedge clk);
 end
 release core.core.ppu.spriteeval.Savestate_OAMAddr;
 release core.core.ppu.spriteeval.Savestate_OAMWriteData;
 release core.core.ppu.spriteeval.Savestate_OAMWrEn;
 repeat(8)@(negedge clk);reset=0;wait(init_done);
 begin : run_boot
   repeat(4000000)begin
     @(negedge clk);
     if(ppu_samples>=4096 && grants>=1000)disable run_boot;
   end
 end
 if(cpu_samples<1000 || grants==0 || service_fault || arb_fault)$fatal(1,"boot coverage CPU=%d grants=%d",cpu_samples,grants);
 $display("PASS mixed boot CPU=%0d CHR_ROM=%0d CHR_RAM=%0d fill=%0d IRQ=%0d",cpu_samples,ppu_samples,ram_samples,grants,irqs);$finish;
end
