// Restore the user's native snapshot through the core's actual word walker.
// Keep ROM service, competing tile fetches, both clocks and the controller live.
reg route_running=0;
integer route_field=0, polls=0, name_reads=0;
reg [31:0] route_hash=0;
always @(posedge clk) if(route_running)begin
 if(pad_strobe[0] && buttons==1)polls++;
 if(ce && pr && pa[21:18]==8)name_reads++;
 if(ce && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
   route_hash<={route_hash[26:0],route_hash[31:27]} ^ color;
 if(ce && dot==0 && line_no==241)begin
   $display("ROUTE field=%0d samples=%0d hash=%08x",route_field,name_reads,route_hash);
   route_field++;route_hash<=0;
 end
end
initial begin
 fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
 fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 $readmemh("slot.hex",checkpoint);
 repeat(8)@(negedge clk);reset=0;wait(init_done);
 @(negedge clk);pause_req=1;wait(paused);@(negedge clk);
 load_req=1;@(negedge clk);load_req=0;wait(restored);wait(!sleeping);wait(paused);
 if(loads!=WORDS)$fatal(1,"partial restore %d",loads);
 @(negedge clk);pause_req=0;wait(!paused);route_running=1;
 wait(route_field==10);
 if(polls==0 || name_reads<1000 || !grants || service_fault || arb_fault)
    $fatal(1,"route did not execute");
 $display("PASS metal slot words=%0d A=%0d CHR=%0d fill=%0d",loads,polls,name_reads,grants);
 $finish;
end
initial begin repeat(6000000)@(posedge clk);$fatal(1,"slot route timeout, words=%0d fields=%0d",loads,route_field);end
