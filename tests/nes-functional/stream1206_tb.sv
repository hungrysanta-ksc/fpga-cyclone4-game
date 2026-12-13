// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module stream1206_tb;
 bit clk,reset,stop,start,owned,side_done,side_bank,ack,ack_bank;
 bit [2:0] side_kind;
 bit [31:0] ticket,side_ticket,ack_ticket;
 wire request,write,valid,map_drained,publish,released,target,chunk_end,active,cold,fault,retired;
 wire [1:0] usable;
 wire [31:0] owner;
 wire [11:0] address;
 wire [11:0] physical={address[6],address[11:7],address[5:0]};
 wire [19:0] record,expected;
 reg [7:0] page_q,history_q;
 reg [7:0] pages[0:71*4096-1],history[0:8191];
 integer deadlines[0:31];
 integer tick=0,epoch,delay_ticks,src,dst,f,i,row_no,n,total,reads,off,bad;
 wire [31:0] elapsed=tick-epoch+delay_ticks;
 wire grant=(tick%4)!=0 && (tick%13)!=1 && elapsed>=deadlines[address[11:7]];
 wire take=(tick%7)!=0;
 wire reverse_sample;
 nes_split1204 #(.ROW_MODE(1)) dut(.*);
 always #5 clk=~clk;
 always @(posedge clk)begin
   tick<=tick+1;
   if(request && grant)begin
     page_q<=pages[(f-905)*4096+physical] ^ (bad==1 && dut.backwards && address==0);
     history_q<=history[{target,physical}];reads<=reads+1;
   end
   if(write)begin
     if(record!==expected || record[19:8]!==address || active==target || stop ||
        record[7:0]!==pages[(f-905)*4096+physical])$fatal(1,"journal mismatch");
     history[{target,physical}]<=record[7:0];total<=total+1;
     if(f>=907 && !bad)
       $fdisplay(dst,"%0d %0d %0d %0d %0d %0d",f,elapsed,physical,record[7:0],expected[7:0],chunk_end);
   end
   if(tick>4000000)$fatal(1,"timeout");
 end
 task automatic step;@(negedge clk);endtask
 task automatic replay(input integer frame,input integer mode);
   begin
     f=frame;bad=mode;reads=0;total=0;
     for(i=0;i<32;i++)begin
       deadlines[i]=0;
       if(!mode)begin
         n=$fscanf(src,"%d %d %d",off,row_no,deadlines[i]);
         if(n!=3 || off!=f || row_no!=i)$fatal(1,"deadline");
       end
     end
     epoch=tick;delay_ticks=0;ticket=ticket+1;start=1;owned=1;step();start=0;
     while(!map_drained && !fault && !(mode==2 && total>=1))begin
       if(request && elapsed<deadlines[address[11:7]])begin
         // Skip only clocks with no enabled access. Preserve grant and take phases.
         delay_ticks=delay_ticks+364*((deadlines[address[11:7]]-elapsed)/364);
       end
       step();
     end
     if(mode!=0)begin
       if(mode==1 && !fault)$fatal(1,"missed reverse mismatch");
       stop=1;step();stop=0;
       if(usable||publish||retired)$fatal(1,"stale history");
     end else begin
       if(fault||reads!=8192||total>(cold?4096:128))$fatal(1,"coverage");
       for(i=0;i<4096;i++)
         if(history[target*4096+i]!==pages[(f-905)*4096+i])$fatal(1,"missing byte");
       $fdisplay(dst,"%0d %0d -1 %0d 0 0",f,elapsed,total);
       side_done=1;side_ticket=ticket;side_bank=target;
       for(i=0;i<5;i++)begin side_kind=i;step();end
       side_done=0;step();if(!publish)$fatal(1,"missing receipt");
       ack=1;ack_bank=target;ack_ticket=ticket;step();ack=0;
       if(!retired)$fatal(1,"not retired");
     end
     owned=0;
   end
 endtask
 initial begin
   src=$fopen("deadlines.txt","r");dst=$fopen("ordered.txt","w");
   i=$fopen("pages.bin","rb");n=$fread(pages,i);$fclose(i);
   if(n!=71*4096)$fatal(1,"pages");
   reset=1;step();reset=0;
   replay(905,1);replay(905,2);
   for(integer j=905;j<=975;j++)replay(j,0);
   $display("PASS1206 rows");$finish;
 end
endmodule
