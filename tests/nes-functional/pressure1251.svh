// SPDX-License-Identifier: MIT
// A single cold capture. D2 owns the block until D0 confirms the next token.
 integer done51=0,tries51=0;
 initial begin
   jobs=$fopen("host.txt","r");
   wait(playing && begin_frame);
   while($fscanf(jobs,"%d %d %d %d",g14,op14,n14,gap14)==4 && g14==970)begin
     #(gap14*35712);
     if(op14==209)begin
       while(!reply14[2][0])begin
         #12000000;
         xfer14(208,8,0);
         tries51++;
       end
       if({reply14[3],reply14[4]}!=blocks14 || {reply14[5][0],reply14[6]}!=n14-3)$fatal(1,"size or token");
     end
     start14=cycles;
     xfer14(op14,n14,op14==210 ? blocks14 : (op14==211 ? 1 : 0));
     if(op14==208 && {reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"token");
     if(op14==210)blocks14++;
     $fwrite(logfd,"SPI %0d %0d %0d %0d ",op14,start14,cycles,tries51);
     for(i14=1;i14<n14;i14++)$fwrite(logfd,"%02h",reply14[i14]);
     $fdisplay(logfd,"");
   end
   if(blocks14!=17 || receiver_fault || qmem_fault)$fatal(1,"commit");
   done51=cycles;
 end
