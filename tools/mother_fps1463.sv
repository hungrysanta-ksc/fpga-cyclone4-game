// SPDX-License-Identifier: MIT
`timescale 1ps/1ps
module mother_tb;
 bit clk,mem_clk,reset=1;
 always #23281 clk=!clk;
 integer half_ps=2976;
 always #(half_ps) mem_clk=!mem_clk;
 bit [2:0] div_ppu;
 bit [4:0] div_cpu;
 wire cpu_ce=div_cpu==12,cart_ce=div_cpu==10,reset_noSS=reset,corepause_active=0;
 bit ppumem_read,fetch,fill,slot;
 bit [21:0] ppumem_addr;
 wire cart_ppu_ready;
 @GATE@
 @LAYOUT@
 wire ppu_sample=ppumem_read && div_ppu==4;
 wire ready,req,response,err,valid,fault,safe;
 wire [7:0] value,pixel;
 wire [21:0] addr,tag;
 wire [3:0] reason;
 wire [63:0] detail;
 nes_rom_early svc(.clk(clk),.reset(reset),.ppu_prefetch_valid(1'b0),.ppu_prefetch_address('0),
   .cpu_address_valid(fetch),.ppu_address_valid(1'b0),.cpumem_addr(25'h43210),.cpumem_read(fetch),
   .cpu_sample(fetch && (div_cpu==11 || cpu_ce)),.cpu_valid(valid),.native_core_safe(safe),
   .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(ppu_sample),
   .ppu_data(pixel),.ppu_valid(cart_ppu_ready),.rom_ready(ready),.rom_request(req),
   .rom_address(addr),.rom_response(response),.rom_error(err),.rom_response_address(tag),
   .rom_data(value),.fault_context(detail),.fault(fault),.error_code(reason));
 wire fill_ok,fill_done,arb_fault,mem_ready,mem_req,mem_response,mem_error;
 wire [21:0] mem_addr,mem_tag,physical;
 wire [7:0] mem_data;
 assign mem_tag=native_addr(physical);
 nes_native_arbiter165 #(.SOURCE_HOLDS_KEY(1)) arb(.clk(clk),.reset(reset),.slot(slot),.core_safe(safe),
   .core_request(req),.core_address(addr),.core_ready(ready),.core_response(response),
   .core_error(err),.core_response_address(tag),.core_data(value),
   .fill_request(fill),.fill_abort(1'b0),.fill_address(22'h204000),.fill_generation(16'hffff),
   .fill_ready(fill_ok),.fill_response(fill_done),.mem_ready(mem_ready),.mem_request(mem_req),
   .mem_response(mem_response),.mem_error(mem_error),.mem_response_address(mem_tag),
   .mem_address(mem_addr),.mem_data(mem_data),.fault(arb_fault));
 nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) reader(
   .clk(clk),.mem_clk(mem_clk),.reset(reset),.check_mode(1'b0),.check_request(1'b0),.check_address('0),
   .rom_request(mem_req),.rom_address(layout(mem_addr)),.rom_ready(mem_ready),
   .rom_response(mem_response),.rom_error(mem_error),.rom_response_address(physical),
   .rom_data(mem_data),.psram_data(16'h5151));
 task tick;@(negedge clk);endtask
 integer count,peak,grants;
 task automatic scenario(input integer offset);
   integer waits;
   reset=1;fill=0;slot=0;ppumem_read=0;fetch=0;div_ppu=1;div_cpu=1;
   repeat(4)tick();reset=0;repeat(5)tick();
   fetch=1;while(!valid)tick();tick();
   div_cpu=3;div_ppu=3;slot=1;fill=1;#100;
   if(!fill_ok || !mem_req || !safe)$fatal(1,"no fill grant");
   tick();fill=0;slot=0;grants++;
   // Model late PPU demands at offsets from a qualifying cache-hit fill.
   repeat(offset-1)tick();
   div_cpu=offset==8 ? 11 : 7;
   ppumem_addr=22'h205c0a;ppumem_read=1;waits=0;#100;
   while(sprite_wait) begin tick();waits++;end
   if(waits>peak)peak=waits;
   div_ppu=4;div_cpu=div_cpu+1;#100;
   if(!cart_ppu_ready || pixel!==8'h51 || !valid)$fatal(1,"late %d %d %h",offset,waits,detail);
   tick();if(fault || arb_fault)$fatal(1,"fault %d",reason);
   count++;
 endtask
 initial begin
   count=0;peak=0;grants=0;
   repeat(32)for(integer i=1;i<=8;i++)scenario(i);
   $display("PASS 191 sampled=%0d grants=%0d max_hold=%0d",count,grants,peak);
   $finish;
 end
 initial begin #2000000000;$fatal(1,"timeout");end
endmodule
