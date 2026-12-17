// SPDX-License-Identifier: MIT
 integer i,start_read,len;
 reg [7:0] original[0:262143];
 initial begin
   $readmemh("chr.hex",chr);$readmemh("prg.hex",prg);$readmemh("original.hex",original);
   logfd=$fopen("game.txt","w");gen=1;g=970;count=0;
   repeat(20)step();reset=0;
   while(cycles<8270)step();
   $readmemh("cpu.hex",local_memory.region[0].local_ram.ram.mem);
   $readmemh("nt.hex",local_memory.region[1].nametable.ram.mem);
   $readmemh("wram.hex",local_memory.region[2].local_ram.ram.mem);
   while(console.core.cpu_addr!==16'h96ec || boot)begin
     if(cycles>330000)$fatal(1,"bootstrap %h",console.core.cpu_addr);
     step();
   end
   $readmemh("original.hex",prg);
   $readmemh("slots.hex",frame.cart.slots.packed_lookup.entries);
   frame.cart.slots.bg_size=147;frame.cart.slots.obj_size=128;
   $readmemh("map.hex",history);
   frame.cart.journal.check_map.active=1;
   frame.cart.journal.check_map.usable=3;
   frame.cart.journal.check_map.cold=0;
   frame.cart.journal.compact.rows.extent=32;
   frame.cart.journal.compact.rows.older=32;
   playing=1;
   $display("BOOT1223 %d %d %d",cycles,scanline,cycle);
   while(begin_frame!==1'b1)begin if(cycles>460000)$fatal(1,"no frame");step();end
   live=1;base=cycles;#1;
   while(tick<349000)begin
     if(ready && latest<0)latest=tick;
     step();
   end
   $display("END1223 %d %d %d %d %d %d %d %d %d %d %b %b %d",latest,count,paid,hits,game_prg,game_dmc,oam_reads,begin_t,end_t,freed,frame.cart.reject,frame.cart.failed,dut.cursor);
   if(latest<0 || end_t<0 || freed<end_t || freed-end_t>35102 || !count || !game_dmc)$fatal(1,"invalid capture");
   len=dut.cursor;
   for(i=0;i<len;i++)begin
     address=24'h42a000+i;rd=0;repeat(3)step();
     if(oe_n || $isunknown(data))$fatal(1,"read %d",i);
     $fdisplay(logfd,"D %h",data);
     rd=1;step();
     if(covered!==(i+1==len))$fatal(1,"coverage");
   end
   $fclose(logfd);
   $display("PASS1223 game");$finish;
 end
 initial begin repeat(60) #1000000000;$fatal(1,"timeout");end
endmodule
