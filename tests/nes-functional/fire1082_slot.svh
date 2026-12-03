
reg [7:0] ram_image[0:4095];
reg [5:0] pixels[0:57343];
reg settled=0;
integer completed=0, calls=0, word_index=0;
integer split_fd=0, other_split=0, fine_only=0;
always @(posedge clk)begin
 if(collector.compact.write_cell)begin
   if(collector.compact.mixed_planes)begin
     if(collector.compact.low_tile[7:0]==8'hfd && collector.compact.tile[7:0]==8'hfd
        && collector.compact.low_fine==collector.compact.fine)split_fd++;
     else other_split++;
   end else if(collector.compact.column!=0 && collector.compact.fine!=collector.compact.row_fine)fine_only++;
 end
 settled<=ce;
 if(mem.region[3].wr)ram_image[mem.region[3].addr]<=mem.region[3].value;
 if(measuring1060 && settled && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
   pixels[(line_no-8)*256+dot-2]<=color;
 if(measuring1060 && core.core.cpu_ce && core.core.cpu_Instrnew)calls++;
 if(measuring1060 && captured)begin
   $display("RESUMED field=%0d valid=%b err=%h patch=%h cpu=%0d",field1060,valid_capture,errors,collector.patch_errors,calls);
   $display("PAIR field=%0d fd=%0d other=%0d fine=%0d exceptions=%d",field1060,split_fd,other_split,fine_only,collector.exception_count);
   split_fd=0;other_split=0;fine_only=0;
   if(valid_capture && completed<2)begin
    @GEOMETRY@
    $write("SOURCE %0d ",field1060);for(int i=0;i<57344;i++)$write("%02h",pixels[i]);$display("");
    $write("RAM %0d ",field1060);for(int i=0;i<4096;i++)$write("%02h",ram_image[i]);$display("");
    completed++;
   end
   if(completed==2 && calls>64)begin $display("PASS SH2 physical slot and two resumed fields");$finish;end
   if(field1060>=3 && completed==0)$fatal(1,"no published scene");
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
 packet(4,0,0);
 for(word_index=0;word_index<WORDS;word_index++)begin
   do begin packet(0,0,0); if(rx[1][7])$fatal(1,"fault before word %d",word_index);end while(rx[1]!==31);
   if({rx[2],rx[3]}!==16'(word_index))$fatal(1,"restore order %d",word_index);
   packet(6,word_index,checkpoint[word_index]);
 end
 do packet(0,0,0);while((rx[1]&8'hb7)!==8'h23);
 if(core.core.multi_mapper.mapper.sh2_latch!==checkpoint[35][51:50])$fatal(1,"SH2 latch restore");
 for(int i=0;i<4096;i++)if(ram_image[i]!==checkpoint[98+i/8][8*(i%8)+:8])$fatal(1,"CHR restore %d",i);
 packet(2,0,0);wait(!paused);measuring1060=1;
 $display("RESTORED %0d words",WORDS);
end
initial begin repeat(14500000)@(posedge clk);$fatal(1,"timeout word=%d flags=%h pc=%h line=%d dot=%d",word_index,rx[1],core.core.prg_addr,line_no,dot);end
