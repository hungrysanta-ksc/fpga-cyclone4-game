// Exercise the physical status/word protocol at the old exposed-CPU-address
// boundary. The separate cold-boot test compares all 2146 walker words.
integer cursor=0;
always @(posedge clk) if(!core_reset) begin
 if(port.fault || (sleeping && core_req))
   $fatal(1,"SPI restore overlap at word %d fault=%b ROM=%h",cursor,port.fault,core_key);
end
task automatic restart;
 reset=1; repeat(10)@(negedge clk); reset=0;
 repeat(44000)@(negedge clk); packet(0,0,0);
 if(rx[1]!==3 || !boot_hold || restored || request || sleeping || sw || sr)
   $fatal(1,"stale owner after reset %h",rx[1]);
endtask
task automatic pause_core;
 packet(1,0,0);
 do packet(0,0,0);while(rx[1]!==3);
endtask
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 checking=1;
 restart();packet(2,0,0);
 repeat(5120)@(negedge clk);
 pause_core();packet(3,0,0);
 for(cursor=1;cursor<=4;cursor++)begin
   do packet(0,0,0);while(!rx[1][2]);
   if({rx[2],rx[3]}!==16'(cursor))$fatal(1,"capture index");
   for(int i=0;i<8;i++)checkpoint[cursor][8*i+:8]=rx[4+i];
   packet(5,cursor,checkpoint[cursor]);
 end
 restart();pause_core();pause_core();
 checkpoint[0]={32'd4292,32'd0};
 packet(4,0,0);
 for(cursor=0;cursor<=4;cursor++)begin
   do packet(0,0,0);while(rx[1]!==31);
   if({rx[2],rx[3]}!==16'(cursor))$fatal(1,"restore index");
   packet(6,cursor,checkpoint[cursor]);
 end
 wait(port.pending);
 if(port.file_index!==5)$fatal(1,"checkpoint did not advance");
 restart();
 $display("PASS Fire Emblem SPI capture 1..4, restore 0..4, STOP and cold hold");
 $finish;
end
initial begin repeat(1500000)@(posedge clk);$fatal(1,"SPI timeout word=%d",cursor);end
