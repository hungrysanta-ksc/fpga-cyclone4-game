`timescale 1ns/1ps
// Replay the saved battle's two real mapper reads, with the production
// arbitration, READ16 pins and independent PPU sample check.
module fire1083_battle_fetch;
reg clk=0, memclk=0, reset=1;
always #22.727 clk=!clk;
initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=!memclk; end
reg [15:0] ca=0;
reg [7:0] cd=0;
reg cw=0,pe=0,rd=0,av=0,sample=0,hv=0,cv=0,cs=0;
reg [13:0] pa=0,hint=0;
reg [24:0] cpukey=25'h123;
wire [21:0] key,preview,request_key,reply_key,mem_key,raw_tag,psaddr;
wire cpu_ok,ppu_ok,safe,req,ready,reply,err,bad,af,mem_req,mem_ready,mem_reply,mem_err,ce1,ce2;
wire [7:0] cpu_q,ppu_q,rom_q,mem_q;
wire [3:0] code;
wire trigger;
wire [63:0] context_at_fault;
cart_top cart(.clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b1),.paused(1'b0),
 .prg_ain(ca),.prg_din(cd),.prg_write(cw),.prg_read(1'b0),
 .ppu_access_end(pe),.chr_ain_orig(pa),.chr_read(rd),.chr_write(1'b0),.chr_aout(key),
 .game148_hint_logic(hint),.game148_hint_physical(preview),.game158_preview_write(1'b0),
 .Savestate_MAPRAMAddr(13'd0),.SaveStateBus_Adr(10'd0),.SaveStateBus_Din(64'd0),
 .SaveStateBus_rst(1'b0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0));
nes_rom_early service(.clk(clk),.reset(reset),.native_core_safe(safe),
 .ppu_prefetch_valid(hv && ppu_ok),.ppu_prefetch_address(preview),
 .cpu_address_valid(cv),.cpumem_addr(cpukey),.cpumem_read(cv),.cpu_sample(cs),
 .ppu_address_valid(av),.ppumem_addr(key),.ppumem_read(rd),.ppu_sample(sample),
 .cpu_data(cpu_q),.ppu_data(ppu_q),.cpu_valid(cpu_ok),.ppu_valid(ppu_ok),
 .rom_ready(ready),.rom_request(req),.rom_address(request_key),.rom_response(reply),
 .rom_error(err),.rom_response_address(reply_key),.rom_data(rom_q),
 .fault(bad),.error_code(code),.fault_trigger(trigger),.fault_context(context_at_fault));
nes_native_arbiter165 #(.SOURCE_HOLDS_KEY(1)) arb(.clk(clk),.reset(reset),.slot(1'b0),.core_safe(safe),
 .core_request(req),.core_address(request_key),.core_ready(ready),.core_response(reply),
 .core_error(err),.core_response_address(reply_key),.core_data(rom_q),
 .fill_request(1'b0),.fill_abort(1'b0),.fill_address(22'd0),.fill_generation(16'd0),
 .mem_ready(mem_ready),.mem_request(mem_req),.mem_response(mem_reply),.mem_error(mem_err),
 .mem_data(mem_q),.mem_address(mem_key),.mem_response_address(
 raw_tag[21:18]==8?{raw_tag[21:4],raw_tag[0],raw_tag[3:1]}:raw_tag),.fault(af));
wire [21:0] swizzle=mem_key[21:18]==8?{mem_key[21:4],mem_key[2:0],mem_key[3]}:mem_key;
wire [21:0] pin={psaddr[19:0],ce1,1'b0};
reg [7:0] pattern[0:131071];
function automatic [7:0] chip(input [21:0] p);
 if(p[21])return pattern[{p[16:4],p[0],p[3:1]}]; return p[7:0];
endfunction
nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) reader(
 .clk(clk),.mem_clk(memclk),.reset(reset),.check_mode(1'b0),.check_request(1'b0),.check_address(22'd0),
 .rom_request(mem_req),.rom_address(swizzle),.rom_ready(mem_ready),.rom_response(mem_reply),
 .rom_error(mem_err),.rom_response_address(raw_tag),.rom_data(mem_q),
 .psram_address(psaddr),.psram_1ce(ce1),.psram_2ce(ce2),.psram_data({chip(pin),chip(pin+1'b1)}));
integer tick=0,grant=-1,arrival=-1,bad_age=-1,wrong=0;
reg [63:0] latched_fault=0;
always @(posedge clk)begin
 tick<=tick+1;
 if(req && request_key=='h202fd9)grant=tick;
 if(req && request_key=='h201fd9)wrong++;
 if(reply && reply_key=='h202fd9)arrival=tick;
 if(trigger)begin
    if(!context_at_fault[63] || context_at_fault[24:0]!='h202fd9) $fatal(1,"different fault %h",context_at_fault);
    bad_age=context_at_fault[54:47];
    latched_fault=context_at_fault;
 end
end
task step();@(negedge clk);endtask
task bank(input [15:0] addr,input [7:0] value);
 ca=addr;cd=value;cw=1;step();cw=0;
endtask
integer fd,n,cpu_offset,deadline;
string image;
initial begin
 if(!$value$plusargs("chr=%s",image))$fatal;
 fd=$fopen(image,"rb");n=$fread(pattern,fd);$fclose(fd);if(n!=131072)$fatal;
 if(!$value$plusargs("delay=%d",cpu_offset))cpu_offset=-1;
 repeat(10)step();reset=0;repeat(10)step();
 bank('h8000,2);bank('h8001,8);bank('h8000,4);bank('h8001,4);
 pa='h1fe8;pe=1;step();pe=0;
 cv=1;wait(cpu_ok);step();
 pa='h1fd1;av=1;wait(ppu_ok);step();av=0;
 if(key!='h201fd1 || ppu_q!==pattern['h1fd1])$fatal(1,"wrong low");
 // Optional preceding CPU miss takes the common port; both trials see the
 // same keys, four master clocks per dot and unchanged dot-120 deadline.
 hint='h1fd9;hv=1;
 for(int i=0;i<7;i++)begin
    av=i<4;rd=!av;
    if(i==cpu_offset)cpukey='h124;
    step();
 end
 if(cpu_offset==7)cpukey='h124;
 sample=1;pe=1;step();sample=0;pe=0;hv=0;rd=0;
 pa='h1fd9;av=1;repeat(4)step();av=0;rd=1;repeat(3)step();
 #1;if(key!='h202fd9 || !cpu_ok)$fatal(1,"live key/CPU");
 deadline=tick;cs=1;sample=1;pe=1;step();sample=0;pe=0;cs=0;
 $display("EDGE grant=%0d response=%0d deadline=%0d old_page_reads=%0d age=%0d fault=%0d code=%0d context=%016h",
          grant,arrival,deadline,wrong,bad_age,bad,code,latched_fault);
 if($test$plusargs("fixed"))begin
   if(bad || af || grant<0 || arrival>deadline || arrival<grant || wrong || ppu_q!==pattern['h2fd9])$fatal(1,"high deadline");
   $display("PASS SH2 inspected both ROM planes and concurrent CPU sample");
 end else if(cpu_offset==7)begin
   if(!bad || code!=2 || af || bad_age!=2 || wrong!=1 || latched_fault!==64'he701405fb2202fd9)
     $fatal(1,"original failure differed from hardware STOP %h",latched_fault);
   $display("PASS reproduced physical STOP context");
 end
 $finish;
end
initial begin #100000;$fatal(1,"timeout");end
endmodule
