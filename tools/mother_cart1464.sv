// SPDX-License-Identifier: MIT
// Directed reconstruction. The bus write is a test stimulus, not a captured CPU trace.
module test1464;
 bit clk,reset=1;
 always #5 clk=!clk;
 task step;@(negedge clk);endtask
 bit [2:0] div_ppu=1;
 bit [4:0] div_cpu=3;
 wire cpu_ce=div_cpu==12,cart_ce=div_cpu==10,reset_noSS=reset,corepause_active=0;
 bit [15:0] addr;
 bit [7:0] din;
 bit mw_int,rd,resp,ready;
 wire [13:0] chr_addr=14'h1ff2;
 wire [21:0] ppumem_addr,chr_linaddr,mapper_preview703,rom_address;
 wire ppumem_read=rd;
 wire cart_ppu_ready,rom_request,fault;
 wire sprite_preview699=rd && div_ppu!=4;
 wire [63:0] detail;
 wire [3:0] code;
 wire [7:0] data;
 @GATE@
 @DEMAND@
 cart_top cart(.clk(clk),.ce(cart_ce),.reset(reset),.cpu_ce(cpu_ce),.paused(1'b0),
   .game158_preview_write(@PREVIEW@),.game148_hint_logic(chr_addr),.game148_hint_physical(mapper_preview703),
   .chr_ain_orig(chr_addr),.chr_read(rd),.chr_aout(chr_linaddr),
   .prg_ain(addr),.prg_read(1'b0),.prg_write(mw_int),.prg_din(din),
   .SaveStateBus_Adr('0),.SaveStateBus_wren(1'b0),.SaveStateBus_rst(1'b0),.SaveStateBus_load(1'b0));
 wire [21:0] hint={mapper_preview703[21:4],1'b1,mapper_preview703[2:0]};
 bit [21:0] response_addr;
 nes_rom_early svc(.clk(clk),.reset(reset),.ppu_prefetch_valid(rd && cart_ppu_ready),.ppu_prefetch_address(hint),
   .cpu_address_valid(1'b0),.ppu_address_valid(1'b0),.cpumem_addr('0),.cpumem_read(1'b0),.cpu_sample(1'b0),
   .ppumem_addr(ppumem_addr),.ppumem_read(rd),.ppu_sample(rd && div_ppu==4),
   .ppu_data(data),.ppu_valid(cart_ppu_ready),.rom_ready(ready),.rom_request(rom_request),
   .rom_address(rom_address),.rom_response(resp),.rom_error(1'b0),.rom_response_address(response_addr),
   .rom_data(8'h51),.fault_context(detail),.fault(fault),.error_code(code));
 task wr(input bit odd,input byte d);
  div_cpu=10;mw_int=1;addr=16'h8000+odd;din=d;step();mw_int=0;div_cpu=1;
 endtask
 initial begin
  repeat(3)step();reset=0;
  wr(0,5);wr(1,8'h63);
  rd=1;ready=1;#1;
  if(!rom_request || rom_address!==22'h218ff2)$fatal(1,"prime %h",rom_address);
  response_addr=rom_address;step();ready=0;resp=1;step();resp=0;rd=0;
  wr(1,8'h69);
  // Raw write predicts bank 63 before the next cart edge. An idle
  // port can offer plane one while the low byte appears to be a hit.
  mw_int=1;din=8'h63;div_cpu=6;div_ppu=2;rd=1;ready=1;#1;
  if(!rom_request || chr_linaddr!==22'h21a7f2)$fatal(1,"mapping %h %h",rom_address,chr_linaddr);
  response_addr=rom_address;step();ready=0;div_cpu=7;div_ppu=3;#1;
  if(@LEGACY@)begin
   if(sprite_wait || response_addr!==22'h218ffa)$fatal(1,"old demand");
   step();div_cpu=8;div_ppu=4;#1;
   if(detail!==64'he200c31ff421a7f2)$fatal(1,"context %h",detail);
   step();if(!fault || code!==2)$fatal(1,"wrong fault");
   $display("PASS matched 1463 ROM error 2 e200c31ff421a7f2");
  end else begin
   if(response_addr!==22'h21a7f2)$fatal(1,"new address");
   repeat(6)begin if(!sprite_wait)$fatal(1,"early release");step();end
   resp=1;#1;if(sprite_wait)$fatal(1,"late release");step();
   resp=0;div_cpu=8;div_ppu=4;#1;
   if(!cart_ppu_ready || data!==8'h51)$fatal(1,"sample");
   step();if(fault)$fatal(1,"fault");
   wr(1,8'h63);#1;if(chr_linaddr!==22'h218ff2)$fatal(1,"write");
   $display("PASS 1464 committed ROM address, data and subsequent bank write");
  end
  $finish;
 end
endmodule
