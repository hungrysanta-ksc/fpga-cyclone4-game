integer cpu_reads=0, chr_reads=0;
reg tracking=0;
always @(posedge clk) if(!core_reset)begin
 if(service_fault || arb_fault)$fatal(1,"ROM bus fault %d",code);
 if(tracking && core.rom_cpu_sample && ca<262144)begin
   if(!cpu_valid || cpu_rom_data!==prg[ca[17:0]])$fatal(1,"PRG mismatch %h",ca);
   cpu_reads++;
 end
 if(tracking && ce && pr && pa[21:18]==4'h8)begin
   if(!ppu_valid || ppu_rom_data!==pattern[pa[16:0]])$fatal(1,"CHR mismatch %h",pa);
   chr_reads++;
 end
end
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("slot.hex",checkpoint);
 for(int cold=1;cold>=0;cold--)begin
   reset=1;pause_req=0;boot_hold=cold;tracking=0;
   loads=0;cpu_reads=0;chr_reads=0;
   for(integer pos=0;pos<WORDS;pos++)loaded_word[pos]=0;
   repeat(8)@(negedge clk);reset=0;
   if(!cold)wait(init_done);
   repeat(44000)@(negedge clk);
   pause_req=1;boot_hold=0;wait(paused && rom_idle);
   @(negedge clk);load_req=1;
   @(negedge clk);load_req=0;wait(restored);wait(!sleeping);wait(paused);
   if(loads!=WORDS || core.core.multi_mapper.cartridge.state!==checkpoint[33][31:0])
     $fatal(1,"incomplete restore");
   for(int bank=0;bank<4;bank++)for(int lane=0;lane<8;lane++)
     if(live_palette[6*(4*lane+bank)+:6]!==checkpoint[8+bank][8*lane+:6])
       $fatal(1,"palette mismatch bank=%d lane=%d",bank,lane);
   @(negedge clk);pause_req=0;wait(!paused);tracking=1;
   check_resumed_cpu(0);compare_resumed_picture(0);
   if(cpu_reads<64 || !chr_reads)$fatal(1,"empty ROM trace");
   $display("ORACLE cold=%0d CPU=%0d CHR=%0d",cold,cpu_reads,chr_reads);
   @(negedge clk);
 end
 $display("PASS both pause boundaries match original PRG, CHR and palette");$finish;
end
initial begin repeat(4200000)@(posedge clk);$fatal(1,"sample replay timeout");end
