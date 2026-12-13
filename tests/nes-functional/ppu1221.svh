// SPDX-License-Identifier: MIT
// PPU fetch identities from geometry230. A read is issued early enough to
// service the original strobe. Capture only a checked response at the strobe.
 localparam HBLANK=(240*341-2644)*4;
 integer drop_addr,frame_no;
 integer streams,buses,remaining,ops,when_ppu,ppu_addr,next_cpu,physical,op,value;
 integer hits,issued_cpu,reads_cpu,dmc_ops,paired,qualified;
 reg [7:0] prg[0:262143];
 reg [15:0] sample_expected;
 reg [24:0] prg_addr;
 reg [7:0] expected_cpu;
 integer begin_cpu,role;
 bit playing,inject;
 task automatic next_ppu;
   if(remaining>0)begin
     if($fscanf(streams,"%d %d %d",when_ppu,ppu_addr,sample_expected)!=3)$fatal(1,"pair");
     remaining--;
   end else when_ppu=999999;
 endtask
 task automatic advance_cpu;
   if(ops>0)begin
     if($fscanf(buses,"%d %d %d %d",next_cpu,physical,op,value)!=4)$fatal(1,"bus");
     ops--;
   end else next_cpu=999999;
 endtask
 task automatic stimulus;
   if($fscanf(streams,"%d %d",frame_no,remaining)!=2 || frame_no!=g)$fatal(1,"ppu g");
   if($fscanf(buses,"%d %d",frame_no,ops)!=2 || frame_no!=g)$fatal(1,"cpu g");
   hits=0;issued_cpu=0;reads_cpu=0;dmc_ops=0;paired=0;qualified=0;
   role=0;begin_cpu=-100;prg_addr='1;
   next_ppu();advance_cpu();playing=1;
 endtask
 wire demand=playing && tick>=when_ppu-12 && tick<=when_ppu;
 wire sample=demand && tick==when_ppu;
 wire cpu_en=playing && role!=0 && tick-begin_cpu<12;
 wire consume_cpu=cpu_en && tick-begin_cpu==10;
 wire ppu_ok,cpu_ok,core_safe,service_fault;
 wire [15:0] planes;
 wire [7:0] pd,cd;
 wire [3:0] cause;
 wire [21:0] paddr=demand?{5'h10,ppu_addr[16:0]}:22'h3a0000;
 wire [21:0] core_address;
 wire core_request;
 wire eligible=!playing ? inject :
     (cpu_en && role==1 && tick-begin_cpu==3 && tick>=FIRST && tick<LAST);
 nes_rom_early service(.clk(clk),.reset(reset),.native_core_safe(core_safe),
   .sample_pair(planes),.chr_plane1(bg_word),.cpu_address_valid(cpu_en),.ppu_address_valid(demand),
   .cpumem_addr(cpu_en?prg_addr:25'h380000),.cpumem_read(cpu_en),.cpu_sample(consume_cpu),
   .ppumem_addr(paddr),.ppumem_read(demand),.ppu_sample(sample),.ppu_prefetch_valid(1'b0),
   .ppu_prefetch_address(22'd0),.cpu_data(cd),.cpu_valid(cpu_ok),.ppu_data(pd),.ppu_valid(ppu_ok),
   .rom_ready(core_ready),.rom_request(core_request),.rom_address(core_address),
   .rom_response(core_response),.rom_error(core_error),.rom_response_address(core_response_address),
   .rom_data(core_data),.error_code(cause),.fault(service_fault));
 always @(negedge clk)if(playing)begin
   if(tick==when_ppu+1)next_ppu();
   if(tick==next_cpu)begin
     begin_cpu=next_cpu;role=op;expected_cpu=value;prg_addr=physical;advance_cpu();
   end
 end
 always @(posedge clk)if(playing)begin
   if(service_fault)$fatal(1,"service fault %d",cause);
   if(sample)begin
     if(!ppu_ok || planes!==sample_expected)$fatal(1,"planes %d %d %h %h",g,tick,planes,sample_expected);
     paired<=paired+1;
   end
   if(eligible && core_safe && core_ready)qualified<=qualified+1;
   if(consume_cpu)begin
     if(!cpu_ok || cd!==expected_cpu)$fatal(1,"PRG or DMC %d %d",g,tick);
     reads_cpu<=reads_cpu+1;
     if(role==2)dmc_ops<=dmc_ops+1;
   end
   if(core_request && !core_address[21])issued_cpu<=issued_cpu+1;
   if(dut.source.cache_reply)hits<=hits+1;
   if(dut.source.shared_req && dut.source.shared_ready && (!eligible || !core_safe || core_request))
     $fatal(1,"unqualified");
 end
