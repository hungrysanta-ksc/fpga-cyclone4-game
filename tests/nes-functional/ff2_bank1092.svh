// Use the actual mapper pins. Only the logical CPU and PPU addresses are driven.
integer phase_ppu,edge_cpu,grants,commits;
reg [63:0] actual;
reg [7:0] old_byte,new_byte;
always @(posedge clk)if(watch)begin
 if(req && request_key=='h07fe69)grants++;
 if(trigger && !failed)begin failed=1;actual=context_at_fault;end
 if(hold)begin
   if(ce || core.core.cpu_ce || core.core.cart_ce || cs || core.shadow_slot)$fatal(1,"held strobe");
   stalls++;
 end
 if(core.core.cpu_ce)begin
   commits++;
   if(FIX && (!cpu_ok || cpu_q!==new_byte || cpukey!='h07fe69 ||
      !(service.cpu_reply || (service.cpu_line_valid[1] && service.cpu_line_tag[1]==16'hffcd))))$fatal(1,"old byte consumed");
 end
end
task automatic switch_bank;
 begin
   watch=0;reset=1;failed=0;actual=0;stalls=0;grants=0;commits=0;
   force core.core.mr_int=0;force core.core.mw_int=0;force core.core.chr_read=0;
   force core.core.prg_addr=16'hfe69;force core.core.chr_addr=14'h0000;
   force core.core.cycle=1;force core.core.ppu.cycle=1;force core.core.ppu.scanline=68;
   repeat(12)@(negedge clk);reset=0;
   wait(!core.core.reset_noSS);repeat(12)@(negedge clk);
   force core.core.multi_mapper.cartridge.control=5'h1c;
   force core.core.multi_mapper.cartridge.chr0=0;
   force core.core.multi_mapper.cartridge.chr1=5'h10;
   core.core.div_cpu=1;core.core.div_ppu=1;
   force core.core.mr_int=1;
   wait(cpu_ok && !service.busy);@(negedge clk);
   if(cpukey!=='h03fe69 || cpu_q!==old_byte || service.busy || service.age!=5)$fatal(1,"initial PRG %h %h age=%d",cpukey,cpu_q,service.age);
   // A12 can toggle just as the last open-bus or CPU sampling tick starts.
   core.core.div_cpu=edge_cpu;core.core.div_ppu=phase_ppu;
   force core.core.chr_addr=14'h1000;watch=1;
   repeat(10)@(negedge clk);
   watch=0;
   $display("BANK fixed=%d div=%d phase=%d holds=%d issue=%d cpu=%d code=%d context=%h",FIX,edge_cpu,phase_ppu,stalls,grants,commits,code,actual);
   if(FIX)begin
     if(bad || af || failed || grants!=1 || commits!=1 || stalls==0 || stalls>15)$fatal(1,"retirement");
   end else if(edge_cpu==12 || phase_ppu==4)begin
     if(!failed || actual!==64'h140287fcd207fe69 || code!=1)$fatal(1,"expected battle context");
   end else if(failed || bad)$fatal(1,"old div11 hold");
 end
endtask
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 old_byte=prg['h03fe69];new_byte=prg['h07fe69];
 for(edge_cpu=11;edge_cpu<=12;edge_cpu++)for(phase_ppu=1;phase_ppu<=4;phase_ppu++)switch_bank();
 // Both original ROM locations hold 8D. Distinguish them in a separate RAM
 // model pass so an alias cannot pass on data equality alone.
 if(FIX)begin
   prg['h07fe69]=~old_byte;new_byte=~old_byte;
   edge_cpu=12;phase_ppu=4;switch_bank();
   $display("PASS different bytes on opposite PRG banks");
 end
 $display("PASS deadline replay FF2 bank switch");$finish;
end
initial begin repeat(4000)@(posedge clk);$fatal(1,"timeout");end
endmodule
