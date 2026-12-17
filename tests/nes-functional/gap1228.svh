// SPDX-License-Identifier: MIT
// Same clock and pins as the input mailbox. Both Mesen queue accesses
// and D0 retries use the continuous source counter (one tick = 46560 ps).
 wire out_selected,out_miso,out_fault;
 wire [31:0] retired28;
 service1218 #(.LEAD(PHASE_PS?6:24)) output28(clk,dst_clk,reset,ss14,sck14,mosi14,
                 cycles,out_selected,out_miso,out_fault,retired28);
 always @(posedge dst_clk)if(!reset && (out_fault || (out_selected && s_spi)))
   $fatal(1,"output fault or select overlap");
 integer side28,ix28;
 reg [7:0] frame28[0:59];
 initial begin
   side28=$fopen("output28.txt","r");
   wait(!reset);
   // Warm checkpoint after packets 907..969 have all retired.
   @(negedge dst_clk);
   output28.sink.accepted=63;
   output28.sink.retired=63;
   output28.sink.previous_retired=1;
 end
 task automatic service28(input integer slot);
   integer j,b,n,t,start_tx;
   reg [7:0] captured[0:39];
   reg [7:0] value,r;
   begin
     t=cycles;
     n=slot==1?40:20;
     if(slot==1)for(j=0;j<60;j++)
       if($fscanf(side28,"%h",frame28[j])!=1)$fatal(1,"short tx");
     if(slot==3 && retired28!=g14-969)$fatal(1,"E0 before packet ACK");
     // E1 CS rises just before tick 3500. Let the synchronizers
     // observe the edge before the first CPU access.
     repeat(851)@(negedge clk);
     start_tx=cycles;
     ss14=0;#200000;
     for(j=0;j<n;j++)begin
       value=slot==1?frame28[j]:(j==0?8'he0:0);
       for(b=7;b>=0;b--)begin
         mosi14=value[b];#192000;sck14=1;
         r[b]=out_selected?out_miso:0;
         #192000;sck14=0;
       end
       if(slot==3 && j>0 && r!==frame28[40+j])$fatal(1,"credit mismatch %d %d %h",g14,j,r);
       captured[j]=slot==1?value:r;
     end
     #200000;ss14=1;#2000000;
     $fwrite(logfd,"SIDE28 %0d %0d %0d %0d ",g14,t,start_tx,n);
     for(j=0;j<n;j++)$fwrite(logfd,"%02h",captured[j]);
     $fdisplay(logfd," %0d",cycles);
     if(cycles-t>3600 || receiver_fault || out_fault)$fatal(1,"side overrun");
   end
 endtask
