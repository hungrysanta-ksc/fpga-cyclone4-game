// SPDX-License-Identifier: MIT
 reg req=0,we=0;
 reg [12:0] qa;
 reg [7:0] qd;
 wire [7:0] qout;
 wire qdone,soen,swen;
 wire [18:0] ra;
 tri [7:0] bus;
 reg [7:0] model;
 assign bus=!soen?model:8'hzz;
 nes_queue_ram1208 queue_ram(.clk(clk),.reset(reset||stop),
   .qmem_req(req),.qmem_we(we),.qmem_addr(qa),.qmem_wdata(qd),
   .qmem_rdata(qout),.qmem_done(qdone),.ram_addr(ra),.ram_data(bus),.*);
 task automatic extra_checks;
   integer k,j;
   reg [9:0] before_wrap;
   begin
     for(k=0;k<4;k++)begin
       wait(!busy);cycle();start=1;cycle();start=0;
       // Reject noncanonical attributes, zero slot, a missing column
       // and a ninth outstanding row before touching its physical slot.
       for(j=0;j<=(k==3?264:k==2?1:0);j++)begin
         map_put=1;word_at=(j/33)*32+(j%33==32?1024:j%33);
         if(k==2 && j==1)word_at=2;
         value=k==0?16'h2101:k==1?16'h2000:16'h2401+j/33;
         if(j==264)before_wrap=dut.compact.rows.scratch[0];
         cycle();map_put=0;
       end
       if(!fault || active || (k==3 && before_wrap!==dut.compact.rows.scratch[0]))
         $fatal(1,"accepted bad map %d",k);
       cancel();
     end
     for(k=0;k<4;k++)begin
       qa=k<2?13'h880:13'h1fff;qd=8'h5a+k;req=1;we=!k[0];
       for(j=1;j<=5;j++)begin
         cycle();
         if(ra!=={6'b111110,qa} || qdone!==(j==5) || soen!==we ||
            swen!==!(we && (j==2 || j==3)))$fatal(1,"queue phase");
         if(!swen)model=bus;
         if(we && bus!==qd || !we && qdone && qout!==qd-8'd1)$fatal(1,"queue data");
       end
       req=0;cycle();
     end
     req=1;we=1;cycle();cycle();stop=1;cycle();req=0;
     if(!soen || !swen || qdone || bus!==8'hzz)$fatal(1,"queue stop");
     stop=0;
     $display("PASS1208 queue and row guards");
   end
 endtask
