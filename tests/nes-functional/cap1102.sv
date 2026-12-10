`timescale 1ns/1ps
module cap2;
parameter FIX=1;
reg eligible=0;
wire hold;
wire [7:0] plane,pixel;
reg clk=0,memclk=0, reset=1,ppu=0,sample=0;
always #22.727 clk=!clk;
always #2.976 memclk=!memclk;
wire ready,req,resp,err,pvalid,cvalid,fault,memready,memreq,memresp,memerr;
nes_sprite_wait1069 waiter(.clk(clk),.reset(reset),.eligible(eligible),.response_valid(pvalid),.hold(hold));
wire [21:0] addr,tag,maddr,mtag;
wire [7:0] data,mdata;
wire [63:0] ctx;
wire [3:0] code;
wire [21:0] paddr=ppu?22'h217f3d:22'h3a0000;
nes_rom_early dut(@PLANES@.clk(clk),.reset(reset),.ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
.cpu_address_valid(!reset),.ppu_address_valid(1'b0),.cpumem_addr(25'd16),.cpumem_read(!reset),.cpu_sample(sample),
.ppumem_addr(paddr),.ppumem_read(ppu),.ppu_sample(sample),.cpu_valid(cvalid),.ppu_valid(pvalid),
.rom_ready(ready),.rom_request(req),.rom_address(addr),.rom_response(resp),.rom_error(err),
.rom_response_address(tag),.rom_data(data),.fault_context(ctx),.fault(fault),.error_code(code));
nes_native_arbiter165 #(.SOURCE_HOLDS_KEY(1)) arb(.clk(clk),.reset(reset),.slot(1'b0),.core_safe(1'b0),
.core_request(req),.core_address(addr),.core_ready(ready),.core_response(resp),.core_error(err),
.core_response_address(tag),.core_data(data),.fill_request(1'b0),.fill_abort(1'b0),.fill_address(22'd0),.fill_generation(16'd0),
.mem_ready(memready),.mem_response(memresp),.mem_error(memerr),.mem_data(mdata),.mem_address(maddr),.mem_request(memreq),
.mem_response_address(mtag[21:18]==8?{mtag[21:4],mtag[0],mtag[3:1]}:mtag));
nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) phy(.clk(clk),.mem_clk(memclk),.reset(reset),
.check_mode(1'b0),.check_request(1'b0),.check_address(22'd0),
.rom_request(memreq),.rom_address(maddr[21:18]==8?{maddr[21:4],maddr[2:0],maddr[3]}:maddr),
.rom_ready(memready),.rom_response(memresp),.rom_error(memerr),.rom_response_address(mtag),.rom_data(mdata),.bg_word(plane),.psram_data(16'h5ac3));
integer passed=0;
initial begin
 for(int phase=0;phase<32;phase++)begin
  reset=1;ppu=0;sample=0;eligible=0;repeat(6+phase)@(negedge clk);reset=0;
  wait(cvalid);@(negedge clk);ppu=1;@(posedge clk);
  if(!req || addr!==(FIX?22'h217f35:22'h217f3d))$fatal(1,"address %h",addr);
  repeat(2)@(negedge clk);eligible=FIX;
  @(negedge clk);while(hold)@(negedge clk);
  eligible=0; sample=1;@(posedge clk);
  if(!FIX && ctx!==64'he70142fe7a217f3d)$fatal(1,"wrong incident %h",ctx);
  if(FIX && (!pvalid || !cvalid || pixel!==8'hc3))$fatal(1,"wrong CHR plane %h",pixel);
  @(negedge clk);
  if(FIX?fault:(!fault || code!=2))$fatal(1,"fault %d",code);
  passed++;
 end
 $display("PASS incident fixed=%0d trials=%0d",FIX,passed);$finish;
end
initial begin #1000000; $fatal;end
endmodule
