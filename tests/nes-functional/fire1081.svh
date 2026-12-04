reg [7:0] ram_image[0:4095];
always @(posedge clk) if(mem.region[3].wr) ram_image[mem.region[3].addr] <= mem.region[3].value;
reg previous_ce;
reg [5:0] pixels[0:57343];
always @(posedge clk) begin
 previous_ce<=ce;
 if(previous_ce && measuring1060 && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
   pixels[(line_no-8)*256+dot-2]<=color;
end
integer visible_fields=0, writable_fetches=0, immutable_fetches=0;
always @(posedge clk) if(!core_reset && ce && pr && pa[21:18]==4'h8) begin
 if(pa[17:12]==6'h20) writable_fetches++; else immutable_fetches++;
end
reg [63:0] colors=0;
always @(posedge clk) if(measuring1060)begin
 if(previous_ce && line_no>=8 && line_no<232 && dot>=2 && dot<=257)colors[color]<=1;
 if(captured)begin
  $display("FIELD %0d valid=%b errors=%h patch=%h colors=%h pc=%h CHR=%0d/%0d",
    field1060,valid_capture,errors,collector.patch_errors,colors,core.core.prg_addr,
    immutable_fetches,writable_fetches);
  if($countones(colors)>=2)begin
   if(valid_capture!==1 || errors!==0 || collector.patch_errors!==0)$fatal(1,"rejected opening");
   visible_fields++;
   if(visible_fields<=2)begin
    @GEOMETRY@
    $write("SOURCE %0d ",field1060);for(int i=0;i<57344;i++)$write("%02h",pixels[i]);$display("");
    $write("RAM %0d ",field1060);for(int i=0;i<4096;i++)$write("%02h",ram_image[i]);$display("");
   end
  end
  colors<=0;
 end
end
initial begin
 core.core.ppu.spriteeval.eval_count=0;
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 repeat(8)@(negedge clk);reset=0;wait(init_done);measuring1060=1;
 wait(visible_fields==3 || field1060==65);
 if(visible_fields!=3 || !immutable_fetches)$fatal(1,"missing visible fields");
 measuring1060=0;
 @(negedge clk);pause_req=1;wait(paused);@(negedge clk);save_req=1;@(negedge clk);save_req=0;
 wait(sleeping);wait(!sleeping);if(saves!=WORDS || checkpoint[0][63:32]!==2*WORDS)$fatal(1,"save size");
 @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu(0);
 @(negedge clk);reset=1;repeat(10)@(negedge clk);reset=0;wait(init_done);
 @(negedge clk);pause_req=1;wait(paused);@(negedge clk);load_req=1;@(negedge clk);load_req=0;
 wait(restored);wait(!sleeping);wait(paused);
 if(loads!=WORDS)$fatal(1,"restore size");
 @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu(1);
 $display("PASS Fire Emblem cold boot %0d visible fields, save/load %0d words, 64 matching instructions",visible_fields,loads);
 $finish;
end
initial begin repeat(32000000)@(posedge clk);$fatal(1,"timeout");end
