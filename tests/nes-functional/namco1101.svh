task automatic cold_load;
 reset=1; repeat(8)@(negedge clk);reset=0;repeat(44000)@(negedge clk);
 checking=1;
 repeat(2)begin
   packet(1,0,0);
   do packet(0,0,0);while(rx[1]!==3);
 end
 @LOAD@
 if(transient_reads || !restored && !port.finished)$fatal(1,"restore not clean");
 packet(2,0,0);wait(!paused);
endtask

task automatic capture_slot;
 integer ix;
 packet(1,0,0);
 do packet(0,0,0);while(rx[1][1:0]!==3);
 packet(3,0,0);
 for(int w=0;w<WORDS;w++)begin
   ix=(w+1)%WORDS;
   do packet(0,0,0);while(!rx[1][2]);
   if(rx[1][7] || {rx[2],rx[3]}!==16'(ix))$fatal(1,"capture index %d",ix);
   for(int b=0;b<8;b++)checkpoint[ix][8*b+:8]=rx[4+b];
   if($isunknown(checkpoint[ix]))$fatal(1,"unknown save word %d",ix);
   packet(5,ix,checkpoint[ix]);
 end
 do packet(0,0,0);while((rx[1]&8'hb7)!==8'h23);
 $writememh("gameplay.hex",checkpoint);
 $display("SAVE gameplay words=%0d",WORDS);
 packet(2,0,0);wait(!paused);
endtask
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("slot.hex",checkpoint);
 cold_load();
 $display("RESTORED user slot");
 compare_resumed_picture(0);
 capture_slot();
 check_resumed_cpu(0);
 compare_resumed_picture(0);
 cold_load();
 check_resumed_cpu(1);
 compare_resumed_picture(1);
 $display("PASS gameplay SAVE cold LOAD 1649 words, 64 CPU fetches and 61440 pixels");
 $finish;
end
initial begin repeat(34000000)@(posedge clk);$fatal(1,"timeout word=%d status=%h",word_index,rx[1]);end
