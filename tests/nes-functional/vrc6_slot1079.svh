integer frames=0;
integer latches=0;
integer opcount=0;
reg old_latch=0;
reg [63:0] colors=0;
reg [31:0] pixels=0;
always @(posedge clk) if(measuring1060)begin
  old_latch<=pad_strobe[0];
  if(!old_latch && pad_strobe[0])latches++;
  if(core.core.cpu_ce && core.core.cpu_Instrnew)opcount++;
  if(ce && line_no>=8 && line_no<232 && dot>=2 && dot<=257)begin
    colors[color]<=1;
    pixels<={pixels[26:0],pixels[31:27]} ^ {26'b0,color} ^ {23'b0,dot};
  end
  if(captured)begin
    frames++;
    $display("REPLAY frame=%0d up=%b valid=%b err=%h patch=%h colors=%h pixels=%h pc=%h bank=%h pad=%0d ops=%0d",frames,hold_up,valid_capture,errors,collector.patch_errors,colors,pixels,core.core.cpu_addr_full[15:0],core.core.multi_mapper.cartridge.bank16,latches,opcount);
    colors<=0;pixels<=0;
    if(frames==2)hold_up<=1;
    if(frames==48)begin
      if(!latches || !opcount)$fatal(1,"game not polling controller");
      $display("PASS VRC6 physical slot transport");$finish;
    end
  end
end
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("physical.hex",checkpoint);
 repeat(8)@(negedge clk);reset=0;wait(init_done);
 @(negedge clk);pause_req=1;wait(paused);@(negedge clk);load_req=1;
 @(negedge clk);load_req=0;wait(restored);wait(!sleeping);wait(paused);
 if(loads!=WORDS || core.core.multi_mapper.cartridge.control!==checkpoint[33])$fatal(1,"mapper control restore");
 for(int i=0;i<8;i++)if(core.core.multi_mapper.cartridge.pages[i]!==checkpoint[34][8*i+:7])$fatal(1,"CHR page restore");
 @(negedge clk);pause_req=0;wait(!paused);measuring1060=1;
end
initial begin repeat(36000000)@(posedge clk);$fatal(1,"timeout %0d",frames);end
