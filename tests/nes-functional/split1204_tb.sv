// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module split1204_tb;
 bit clk,reset,stop,start,owned,side_done,side_bank,ack,ack_bank;
 bit [2:0] side_kind;
 bit [31:0] ticket,side_ticket,ack_ticket;
 wire request,write,valid,map_drained,publish,released,target,chunk_end,active,cold,fault,retired;
 wire [1:0] usable;
 wire [31:0] owner;
 wire [11:0] address;
 wire [19:0] record,expected;
 reg [7:0] page_q,history_q;
 reg [7:0] pages[0:71*4096-1],history[0:8191];
 bit [4095:0] seen;
 integer cycles=0, writes, chunks, reads, g, mode, stride, fd, outfd, t, last;
 wire grant=(cycles%4)!=0 && (cycles%13)!=1;
 wire take=(cycles%7)!=0;
 wire reverse_sample;
 nes_split1204 dut(.*);
 always #5 clk=~clk;
 always @(posedge clk) begin
   cycles<=cycles+1;
   if(cycles>9000000)$fatal(1,"timeout");
   if(request && grant)begin
     page_q<=pages[(g-905)*4096+address] ^ (mode==1 && dut.backwards && address==0 ? 8'h01:8'h00);
     history_q<=history[{target,address}];
     reads<=reads+1;
   end
   if(write)begin
     if(stop || !owned || target==active || record!==expected || record[19:8]!==address ||
        record[7:0]!==pages[(g-905)*4096+address] || seen[address] || usable[target])
       $fatal(1,"wrong write %d %h",g,record);
     seen[address]<=1;
     history[{target,address}]<=record[7:0];
     writes<=writes+1;
     if(writes-chunks*128>=128)$fatal(1,"chunk overflow");
     if(chunk_end)chunks<=chunks+1;
   end
 end
 task automatic tick;
   @(negedge clk);
 endtask
 task automatic launch(input integer gen,input integer scenario);
   begin
     g=gen;mode=scenario;writes=0;reads=0;chunks=0;seen=0;
     ticket=ticket+1;owned=1;start=1;t=cycles;tick();start=0;
   end
 endtask
 task automatic complete_page(input integer gen,input bit full);
   integer i,elapsed;
   reg bank;
   begin
     launch(gen,0);bank=target;
     if(cold!==full)$fatal(1,"bad base %d",g);
     side_done=1;side_ticket=ticket;side_bank=target;
     for(integer k=0;k<3;k=k+1)begin side_kind=k;tick();end
     side_done=0;
     side_kind=4;side_done=1;tick();side_done=0;
     while(!map_drained)begin
       if(fault||publish||retired||active==bank)$fatal(1,"unexpected state %d",g);
       tick();
     end
     elapsed=cycles-t;
     if(reads!=8192 || chunks!=(writes+127)/128 || (full&&writes!=4096))
       $fatal(1,"coverage %d %d %d",reads,chunks,writes);
     for(i=0;i<4096;i=i+1)
       if(history[bank*4096+i]!==pages[(g-905)*4096+i])$fatal(1,"map %d %d",g,i);
     // Duplicate OAM cannot replace a missing scroll/raw receipt.
     side_kind=2;side_done=1;tick();tick();if(publish||released)$fatal(1,"early side");
     side_kind=3;side_ticket=ticket-1;side_bank=bank;tick();
     tick();if(publish)$fatal(1,"old side");
     side_ticket=ticket;side_bank=!bank;tick();
     tick();if(publish)$fatal(1,"wrong bank");
     side_bank=bank;tick();side_done=0;tick();
     if(publish||released)$fatal(1,"early map receipt counted");
     side_kind=4;side_done=1;tick();side_done=0;tick();owned=0;
     if(!publish)$fatal(1,"missing publish");
     ack=1;ack_ticket=ticket-1;ack_bank=bank;tick();
     if(retired || usable[bank])$fatal(1,"old ACK");
     ack_ticket=ticket;ack_bank=!bank;tick();
     if(retired || usable[bank])$fatal(1,"cross-bank ACK");
     ack_bank=bank;tick();ack=0;
     if(!retired || active!=bank || !usable[bank])$fatal(1,"missing ACK");
     $fdisplay(outfd,"%0d %0d %0d %0d %0d %0d %0d",stride,g,bank,full,writes,chunks,elapsed);
   end
 endtask
 task automatic recovery;
   begin
     tick();
     if(usable!=0||publish||retired)$fatal(1,"invalid recovery");
     complete_page(905,1);complete_page(906,1);complete_page(907,0);
   end
 endtask
 initial begin
   fd=$fopen("pages.bin","rb");
   if($fread(pages,fd)!=71*4096)$fatal(1,"no data");
   $fclose(fd);
   outfd=$fopen("results.txt","w");
   for(stride=1;stride<=4;stride=stride+1)begin
     reset=1;tick();reset=0;
     complete_page(905,1);complete_page(906,1);
     last=906;
     while(last<975)begin
       last=last+stride>975?975:last+stride;
       complete_page(last==975 && stride==1?975:last-(stride>1),0);
     end
     if(g<975)complete_page(975,0);
   end
   stride=0;
   // Probe exact window edges, including a long clean tail and zero writes.
   for(integer k=0;k<5;k=k+1)begin
     integer size;
     case(k)
       0:size=0;1:size=127;2:size=128;3:size=129;default:size=255;
     endcase
     reset=1;tick();reset=0;complete_page(905,1);complete_page(906,1);
     for(integer i=0;i<4096;i=i+1)pages[70*4096+i]=pages[i]^(i<size?1:0);
     complete_page(975,0);
     if(writes!=size)$fatal(1,"incorrect count");
   end
   // Interrupt a warm 129-byte update after its first 128 records.
   reset=1;tick();reset=0;complete_page(905,1);complete_page(906,1);
   for(integer i=0;i<4096;i=i+1)pages[70*4096+i]=pages[i]^(i<129?1:0);
   launch(975,0);
   while(chunks==0)tick();
   if(cold || writes!=128 || usable[target] || publish || retired)$fatal(1,"partial warm");
   stop=1;tick();stop=0;recovery();
   // Force a repeatable 256/257-byte boundary against a known valid bank.
   reset=1;tick();reset=0;complete_page(905,1);complete_page(906,1);
   for(integer i=0;i<4096;i=i+1)pages[70*4096+i]=pages[i]^(i<256?1:0);
   complete_page(975,0);
   if(writes!=256 || chunks!=2)$fatal(1,"limit");
   for(integer i=0;i<4096;i=i+1)pages[70*4096+i]=pages[4096+i]^(i<257?1:0);
   launch(975,0);
   while(!fault)begin if(released||retired)$fatal(1,"overflow");tick();end
   if(writes!=256)$fatal(1,"missing split");
   recovery();
   launch(908,1);
   while(!fault)begin if(released||retired)$fatal(1,"reverse corruption");tick();end
   recovery();
   // Simulate an overwritten generation while the selected page is live.
   launch(908,0);while(writes==0)tick();ticket=ticket+1;tick();
   if(!fault || write)$fatal(1,"overwrite");
   recovery();
   // Abort between groups in a cold transfer and again before final ACK.
   stop=1;tick();stop=0;launch(905,0);
   while(chunks<1)tick();
   stop=1;tick();stop=0;recovery();
   launch(908,0);side_done=1;side_ticket=ticket;side_bank=target;
   for(integer k=0;k<4;k=k+1)begin side_kind=k;tick();end
   side_done=0;while(!map_drained)tick();
   side_done=1;side_kind=4;tick();side_done=0;tick();
   if(!publish)$fatal(1,"lost display");
   stop=1;ack=1;ack_ticket=ticket;ack_bank=target;tick();stop=0;ack=0;
   recovery();
   $fclose(outfd);
   $display("PASS1204");$finish;
 end
endmodule
