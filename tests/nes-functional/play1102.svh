task automatic reload(input bit cancel);
 @(negedge clk);reset=1;pause_req=0;boot_hold=1;tracking=0;
 loads=0;
 for(integer i=0;i<WORDS;i++)loaded_word[i]=0;
 repeat(8)@(negedge clk);reset=0;
 repeat(44000)@(negedge clk);
 pause_req=1;boot_hold=0;wait(paused && rom_idle);
 @(negedge clk);load_req=1;
 @(negedge clk);load_req=0;
 if(cancel)begin
  wait(loads==40);
  @(negedge clk);reset=1;pause_req=0;
  repeat(8)@(negedge clk);
  if(request || sleeping || sw || sr || restored)$fatal(1,"STOP left partial load active");
 end else begin
  wait(restored);wait(!sleeping);wait(paused);
  if(loads!=WORDS)$fatal(1,"incomplete restore");
  for(int bank=0;bank<4;bank++)for(int lane=0;lane<8;lane++)
   if(live_palette[6*(4*lane+bank)+:6]!==checkpoint[8+bank][8*lane+:6])
     $fatal(1,"palette mismatch");
  @(negedge clk);pause_req=0;wait(!paused);tracking=1;
 end
endtask
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("slot.hex",checkpoint);
 reload(0);
 check_resumed_cpu(0);
 $display("SCENE first instruction=%h",resume_fetch[0]);$fflush();
 if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");
 compare_resumed_picture(0);
 @(negedge clk);pause_req=1;wait(paused && rom_idle);
 @(negedge clk);save_req=1;@(negedge clk);save_req=0;
 wait(sleeping);wait(!sleeping);
 if(saves!=WORDS || checkpoint[0][63:32]!==5316)$fatal(1,"bad save");
 for(int w=0;w<WORDS;w++)if($isunknown(checkpoint[w]))$fatal(1,"unknown saved word %d",w);
 $writememh("gameplay.hex",checkpoint);
 $display("SAVE gameplay words=%0d",saves);$fflush();
 @(negedge clk);pause_req=0;wait(!paused);
 check_resumed_cpu(0);compare_resumed_picture(0);
 reload(1);reload(0);
 check_resumed_cpu(1);compare_resumed_picture(1);
 if(cpu_reads<64 || !chr_reads)$fatal(1,"empty ROM trace");
 $display("PASS SAVE STOP cold LOAD 64 fetches 61440 pixels PRG=%0d CHR=%0d",cpu_reads,chr_reads);
 $finish;
end
initial begin repeat(5200000)@(posedge clk);$fatal(1,"timeout loads=%d saves=%d",loads,saves);end
endmodule
