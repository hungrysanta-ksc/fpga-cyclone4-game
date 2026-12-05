integer word_index=0, transient_reads=0;
reg [21:0] first_address;
integer denied_index=-1;
always @(posedge clk) begin
 if(!core_reset && port.operation && sleeping && core_req)begin
   if(!transient_reads)begin
     first_address=core_key;
     $display("TRANSIENT word=%0d address=%h pc=%h",word_index,core_key,core.core.prg_addr);
   end
   transient_reads++;
 end
 if(!core_reset && (service_fault || arb_fault))
    $fatal(1,"ROM response fault=%d word=%d",code,word_index);
 if(!core_reset && port.fault)begin
   if(!$test$plusargs("old") || !transient_reads || denied_index!=2)
     $fatal(1,"unexpected fault word=%d req=%d",word_index,transient_reads);
   $display("REPRO checkpoint refused word=%0d after address=%h",denied_index,first_address);
   $finish;
 end
 if(!core_reset && port.operation && request && !port.pending && !port.permitted)begin
    if(paused && !rom_idle)denied_index=port.file_index;
    $display("DENIED index=%d idle=%b paused=%b pending=%b",port.file_index,rom_idle,paused,port.pending);
 end
end

initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("slot.hex",checkpoint);
 repeat(8)@(negedge clk);reset=0;repeat(44000)@(negedge clk);
 checking=1;packet(1,0,0);
 do packet(0,0,0);while(rx[1]!==3);
 // Boot restore pauses again at the first page after checking the file.
 packet(1,0,0);
 do packet(0,0,0);while(rx[1]!==3);
 packet(4,0,0);
 for(word_index=0;word_index<WORDS;word_index++)begin
   do begin packet(0,0,0);if(rx[1][7])$fatal(1,"fault word %d",word_index);end while(rx[1]!==31);
   if({rx[2],rx[3]}!==16'(word_index))$fatal(1,"wrong file index %d",word_index);
   packet(6,word_index,checkpoint[word_index]);
   if(word_index==4 && $test$plusargs("cancel"))begin
     reset=1;repeat(8)@(negedge clk);reset=0;
     repeat(44000)@(negedge clk);packet(0,0,0);
     if(rx[1]!==3 || !boot_hold || restored || request || sleeping || sw || sr)
       $fatal(1,"stale partial restore %h",rx[1]);
     $display("PASS STOP during restore, cold boot held");$finish;
   end
 end
 do packet(0,0,0);while((rx[1]&8'hb7)!==8'h23);
 if(core.core.multi_mapper.cartridge.state!==checkpoint[33][31:0] || transient_reads!=0)
    $fatal(1,"mapper mismatch or spurious read");
 packet(2,0,0); wait(!paused);
 check_resumed_cpu(0);
 compare_resumed_picture(0);
 $display("PASS physical slot %0d SPI words, PSRAM, mapper, 64 CPU reads and visible PPU",word_index);
 $finish;
end
initial begin repeat(10500000)@(posedge clk);$fatal(1,"timeout word=%d status=%h",word_index,rx[1]);end
