// Replay the PRG demand in the slot+A trace at scanline 143 dot 273.
// Leave the production divider, ROM scheduler, arbiter, CDC and PSRAM reader running.
integer tick=0, request_at=-1, grant_at=-1, reply_at=-1, deadline=-1, sampled=-1;
bit watching=0, saw_fault=0;
always @(posedge clk)begin
 tick++;
 if(watching)begin
   if(core_req && core_key==22'h7d3d4 && request_at<0)request_at=tick;
   if(mem_request && mem_key==22'h7d3d4 && grant_at<0)grant_at=tick;
   if(core_reply && reply_key==22'h7d3d4 && reply_at<0)begin
     reply_at=tick;
     if(core_byte!==8'h60)$fatal(1,"wrong PRG byte %h",core_byte);
   end
   if(core.core.div_cpu==11 && deadline<0)deadline=tick;
   if(core.rom_cpu_sample && cpu_valid && sampled<0)sampled=tick;
   if(core.rom_cpu_sample && !cpu_valid && !saw_fault)begin
     if(EXPECT_GOOD || service.fault_context!==64'h44018fa7a807d3d4)$fatal(1,"unexpected sample %h age=%d",service.fault_context,service.age);
     saw_fault=1;
   end
 end
end
task automatic launch(input bit measure);
begin
 force cr=0;force core.core.mr_int=0;
 repeat(8)@(negedge clk);reset=0;wait(init_done);wait(!core.core.reset_noSS && !core.core.multi_mapper.reset);repeat(16)@(negedge clk);
 force core.core.prg_addr=16'hd3d4;force core.core.prg_allow=1;force ca=25'h7d3d4;
 force core.core.div_cpu=7;force core.core.div_ppu=3;
 watching=measure;force core.core.cycle=273;force core.core.mr_int=1;force cr=1;
 @(posedge clk);@(negedge clk);
 force core.core.div_cpu=8;force core.core.div_ppu=4;
 #1;release core.core.div_cpu;release core.core.div_ppu;
end
endtask
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 force cr=0;force core.core.mr_int=0;force core.core.chr_read=0;
 force core.game147_prefetch_hint=0;force core.native_fill_slot=0;
 force core.rom_ppu_address_valid=0;force core.rom_cpu_address_valid=0;
 launch(1);
 repeat(22)@(negedge clk);
 $display("TIMES request=%0d grant=%0d deadline=%0d response=%0d sample=%0d code=%0d",request_at,grant_at,deadline,reply_at,sampled,code);
 if(request_at<0 || grant_at<request_at || deadline!=request_at+4 || reply_at<=deadline || arb_fault)$fatal(1,"timing");
 if(EXPECT_GOOD ? (service_fault || sampled<reply_at) : (!saw_fault || !service_fault || code!=1))$fatal(1,"fault outcome");
 watching=0;reset=1;repeat(4)@(negedge clk);
 if(service_fault || cpu_valid || service.busy || core_req)$fatal(1,"reset");
 if(EXPECT_GOOD)begin
   launch(0);
   // Abort before the PSRAM response and verify no held transaction survives.
   reset=1;@(posedge clk);@(negedge clk);
   if(service_fault || service.busy || cpu_valid)$fatal(1,"abort left pending data");
   repeat(8)@(negedge clk);
   force reply_key=22'h07d3d5;launch(0);
   wait(service_fault);@(negedge clk);
   if(cpu_valid || code!=4)$fatal(1,"wrong CPU response tag consumed");
   reset=1;release reply_key;repeat(8)@(negedge clk);
   force core_reply=0;launch(0);
   wait(core.core.div_cpu==11);
   begin : bound
     integer waits;waits=0;
     while(!service_fault && waits<=17)begin @(posedge clk);@(negedge clk);waits++;end
     if(code!=1 || !service_fault || waits!=16)$fatal(1,"withheld response timeout ticks=%d code=%d",waits,code);
   end
   release core_reply;reset=1;repeat(8)@(negedge clk);
   if(service.busy || service_fault || cpu_valid)$fatal(1,"timeout reset");
   $display("PASS CPU abort while pending, wrong tag rejected, bounded 15-clock wait");
 end
 $display("PASS slot edge cpu good=%b data=60 late=%0d master clocks",EXPECT_GOOD,reply_at-deadline);$finish;
end
initial begin repeat(100000)@(posedge clk);$fatal(1,"edge timeout");end
