// Replay the granted ROM transaction at the diagnosed read edge. The
// surrounding game is not simulated. Keep both dividers and the physical
// PSRAM reader running from the grant through the actual CPU/PPU sample.
`timescale 1ns/1ps
module cart_deadline1091;
localparam CPU=@CPU@, FIX=@FIX@;
localparam [63:0] CONTEXT=CPU?64'h440087fe2003ff10:64'he701400ffe2007ff;
localparam [21:0] TARGET=CPU?22'h03ff10:22'h2007ff;
reg clk=0,memclk=0,reset=1;
always #22.727 clk=!clk;
initial begin if($test$plusargs("phase2"))#2.90;forever #2.976 memclk=!memclk;end
wire [24:0] cpukey;
wire [21:0] key,request_key,reply_key,mem_key,raw_tag,psaddr;
wire [7:0] cpu_q,ppu_q,mem_q,rom_q;
wire cpu_ok,ppu_ok,safe,req,ready,reply,err,bad,af,mem_req,mem_ready,mem_reply,mem_err,ce1,ce2;
wire cv,cs,rd,av,ce,trigger,hold;
wire [3:0] code;
wire [63:0] context_at_fault;
wire [21:0] preview=0;
wire hv=0,sample=ce && rd;
reg [7:0] prg[0:@LAST@];
nes_probe core(.clk(clk),.reset_nes(reset),.cold_reset(reset),.native_oam_address(8'd0),
 .chr_32k(1'b0),.joypad1_data(5'd0),.joypad2_data(5'd0),.tap_ce(ce),
 .cpumem_addr(cpukey),.cpumem_din(cpu_q),.ppumem_addr(key),.ppumem_din(ppu_q),
 .rom_cpu_address_valid(cv),.rom_cpu_sample(cs),.ppumem_read(rd),.rom_ppu_address_valid(av)
 @EXTRA@);
@HOLD@
@BUS@
integer tick=0,grant=-1,arrival=-1,used=-1,stalls=0,fd,n,scenario=0;
bit watch=0,failed=0;
reg [63:0] reason;
always @(posedge clk)begin
 tick++;
 if(watch)begin
  if(req && request_key==TARGET && grant<0)grant=tick;
  if(reply && reply_key==TARGET && arrival<0)arrival=tick;
  if(trigger && !failed)begin failed=1;reason=context_at_fault;end
  if(hold)begin
    if(ce || core.core.cpu_ce || core.core.cart_ce || core.core.shadow_slot_check)$fatal(1,"repeated strobe");
    stalls++;
  end
  if((CPU?cs:sample) && used<0)begin
    used=tick;
    if(FIX && scenario==0)begin
      if(!(CPU?cpu_ok:ppu_ok) || (CPU?cpu_q:ppu_q)!==@BYTE@)$fatal(1,"wrong byte");
      if(!CPU && (!cpu_ok || !cs))$fatal(1,"lost simultaneous CPU");
    end
  end
 end
end
task automatic start;
 begin
  watch=0;reset=1;grant=-1;arrival=-1;used=-1;stalls=0;failed=0;
  force core.core.mr_int=0;force core.core.mw_int=0;force core.core.chr_read=0;
  force core.core.prg_addr=16'hff10;force core.core.prg_allow=1;
  force core.core.ppu.ALE=0;force core.core.ppu.read_2007_delayed=0;force core.core.ppu.write_2007_delayed=0;
  force core.core.ppu.vram_a=14'h07ff;
  force core.core.chr_linaddr=22'h2007ff;force core.core.mapper_preview703=22'h2007ff;
  force core.core.cpumem_addr=CPU?25'h03ff10:25'h01ff10;
  force core.core.cycle=CPU?265:318;
  force core.core.ppu.cycle=CPU?265:318;
  force core.core.ppu.scanline=CPU?90:12;
  repeat(12)@(negedge clk);reset=0;
  wait(!core.core.reset_noSS);repeat(12)@(negedge clk);
  if(!CPU)begin
    // The logged CPU byte was already available when the PPU missed.
    while(core.core.div_cpu!=1)@(negedge clk);
    force core.core.mr_int=1;
    wait(cpu_ok);@(negedge clk);
  end
  core.core.div_cpu=9;core.core.div_ppu=1;
  force core.core.mr_int=1;
  if(!CPU)force core.core.chr_read=1;
  watch=1;
 end
endtask
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 if(!CPU)begin fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;end
 start();
 repeat(24)@(negedge clk);
 $display("EDGE cpu=%d fix=%d grant=%d arrival=%d sample=%d stalls=%d fault=%d context=%h",CPU,FIX,grant,arrival,used,stalls,code,reason);
 if(grant<0 || used<0 || af)$fatal(1,"no grant or sample");
 if(!FIX)begin
   if(!failed || reason!==CONTEXT || code!==(CPU?1:2))$fatal(1,"context");
 end else begin
   if(failed || bad || stalls<1 || arrival<0 || used<arrival)$fatal(1,"late");
   scenario=1;start();@(negedge clk);force service.rom_response=0;
   repeat(26)@(negedge clk);
   if(!failed || code!==(CPU?1:2) || stalls!=15)$fatal(1,"lost timeout %d %d",code,stalls);
   release service.rom_response;
   scenario=2;start();@(negedge clk);force service.rom_response_address=22'h1234;
   repeat(20)@(negedge clk);
   if(!failed || code!=4)$fatal(1,"lost mismatch %d",code);
   release service.rom_response_address;
   scenario=3;start();wait(hold);@(negedge clk);watch=0;reset=1;
   repeat(10)@(negedge clk);
   if(hold || bad || service.busy || reply || af)$fatal(1,"STOP");
 end
 $display("PASS deadline replay CPU=%d fixed=%d",CPU,FIX);$finish;
end
initial begin repeat(2400)@(posedge clk);$fatal(1,"timeout");end
endmodule
