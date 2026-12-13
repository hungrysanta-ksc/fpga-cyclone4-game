// SPDX-License-Identifier: MIT
 integer i,len,n,keyno,seq;
 initial begin
   $readmemh("chr.hex",chr);$readmemh("prg.hex",prg);
   sealed_now=0;gen=1;g=1;count=0;seal=9999999;
   repeat(20)step();reset=0;
   while(!(tap_ce && scanline==9'd7 && cycle==9'd257 && !boot && native_display_mask[3]))begin
     if(cycles>2000000)$fatal(1,"no active frame %d %d %h",scanline,cycle,native_display_mask);
     step();
   end
   base=cycles;live=1;
   while(!endcap)step();
   // Reference RAM exposes the records on the next tick. Assert the
   // end marker only when its last write is visible to the reader.
   sealed_now=1;seal=tick+1;
   // A nonresident single-row OBJ precedes up to 15 distinct BG slots
   // sampled by this PPU. No prerecorded hit list or forced ROM grant.
   keyno=8191;
   while(keyno>0 && masks[keyno][0])keyno--;
   if(!keyno)$fatal(1,"no missing row");
   words[0]={1'b1,8'd1,keyno[12:0],8'd1};
   times[0]=tick;count=1;
   for(i=0;i<48;i++)gold[i]=0;
   gold[16]=chr[keyno*16];gold[17]=chr[keyno*16+8];len=48;
   for(n=0;n<8192 && count<16;n++)if(masks[n]==255)begin
      words[count]={1'b0,count[7:0],n[12:0],8'hff};times[count]=tick;
      for(seq=0;seq<8;seq++)begin
        gold[len]=chr[n*16+seq];gold[len+1]=chr[n*16+seq+8];len+=2;
      end
      count++;
   end
   $display("SEAL1222 %d %d %d %d %d %d",tick,count,ppu_reads,cpu_reads,dmc_reads,cycles);
   if(count<2)$fatal(1,"no BG rows");
   while(!ready)begin
     if(tick>343000)$fatal(1,"late %d %d %d %d",filled,idx,hits,dut.cursor);
     step();
   end
   final_time=tick;
   if(paid!=1 || filled!=1 || completed!=2 || !dmc_reads || !denied ||
      hits!=8*(count-1) || dut.cursor!=len || covered)$fatal(1,"counts %d %d %d %d",paid,hits,dmc_reads,denied);
   for(i=0;i<len;i++)begin
     address=24'h42a000+i;rd=0;repeat(3)step();
     if(oe_n || data!==gold[i])$fatal(1,"byte %d %h %h",i,data,gold[i]);
     rd=1;step();
     if(covered!==(i+1==len))$fatal(1,"coverage");
   end
   ack=1;step();ack=0;live=0;
   repeat(12)begin if(retire)$fatal(1,"early retire");step();end
   permit=1;#1;
   repeat(40)begin if(retire)break;step();end
   if(!retire)$fatal(1,"retire");
   $display("PASS1222 live %0d %0d %0d %0d %0d %0d %0d %0d",cpu_reads,dmc_reads,ppu_reads,hits,denied,earliest,final_time,len);
   $finish;
 end
 initial begin repeat(160) #1000000000;$fatal(1,"timeout");end
endmodule
