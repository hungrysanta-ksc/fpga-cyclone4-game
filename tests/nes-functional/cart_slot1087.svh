initial begin
   fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
   fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
   $readmemh("physical.hex",checkpoint);
   repeat(8)@(negedge clk);reset=0;wait(init_done);
   repeat(44000)@(negedge clk);
   pause_req=1;wait(paused);@(negedge clk);load_req=1;
   @(negedge clk);load_req=0;wait(restored);wait(!sleeping);wait(paused);
   if(loads!=WORDS || core.core.multi_mapper.cartridge.state!==checkpoint[33][31:0])
      $fatal(1,"slot load words=%0d mapper=%h expected=%h",loads,core.core.multi_mapper.cartridge.state,checkpoint[33]);
   @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu(0);
   compare_resumed_picture(0);
   $display("PASS physical slot %0d words, mapper, 64 CPU reads and visible PPU",loads);$finish;
 end
 initial begin repeat(4500000)@(posedge clk);$fatal(1,"timeout at %0d",loads);end
