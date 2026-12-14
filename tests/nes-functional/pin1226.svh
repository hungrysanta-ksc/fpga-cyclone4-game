// SPDX-License-Identifier: MIT
 // Preserve the queue ownership until the encoder's last byte. The
 // receiver sees only pins. Source words below are for offline comparison.
 always @(posedge clk) begin
   if(src_valid && src_ready)$fdisplay(logfd,"S %0d %h",cycles,src_data);
   if(ack_in)$fdisplay(logfd,"K %0d %0d %b",cycles,source_g,source_yes);
 end
 integer count26,tries26;
 // First retry returns to poll() from the previous D2 or D3 call.
 // Subsequent retries are idle polls. Re-entry also skips the cached
 // positive-status path at D1. The linked replay checks all four costs.
 localparam FULL_RETRY=EXACT_RETRY;
 integer retry26;
 initial begin
   jobs=$fopen("host.txt","r");
   wait(!reset);
   for(count26=970;count26<=975;count26++)begin
     wait(live && g==count26);
     repeat(18)begin
       rc14=$fscanf(jobs,"%d %d %d %d %d %d %d\n",g14,j14,op14,n14,argument14,gap14,wait14);
       if(rc14!=7 || g14!=count26)$fatal(1,"host record %d %d",rc14,g14);
       if(FULL_RETRY && op14==209 && j14>0 && tries26>0)
         gap14-=j14==4 ? 141 : 176;
       #(gap14*35712);
       if(op14==209)n14=off14+3;
       if(op14==210)argument14=blocks14;
       if(op14==211)argument14=g14-969;
       start14=cycles;tries26=0;
       xfer14(op14,n14,argument14);
       if(op14==208 && wait14!=0)begin
         while(!reply14[2][0])begin
           status14++;tries26++;
           retry26=wait14;
           if(FULL_RETRY && tries26==1 && j14>0)retry26=j14==4 ? 140 : 166;
           #(retry26*35712);
           start14=cycles;
           xfer14(208,8,0);
         end
         if({reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"status token");
         off14={reply14[5][0],reply14[6]};
         if(off14<1 || off14>256)$fatal(1,"size");
       end
       $fdisplay(logfd,"I %0d %0d %0d %0d %0d %0d %0d",g14,j14,op14,n14,start14,cycles,tries26);
       if(op14==209)begin
         for(i14=1;i14<n14;i14++)$fdisplay(logfd,"Y %h",reply14[i14]);
       end
       if(op14==210)blocks14++;
     end
     $display("PIN1226 %d %d",count26,cycles);
   end
   host_done=1;
 end
