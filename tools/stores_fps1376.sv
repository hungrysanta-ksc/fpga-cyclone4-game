// SPDX-License-Identifier: MIT
module stores1376;
 bit clk,reset=1,changed,start,collecting,discard,retire,display;
 bit [11:0] addr;
 bit [7:0] value,live[0:4095],q,oldq;
 wire [12:0] scan,oscan;
 wire ok,oldok,conflict;
 always @(posedge clk)begin
   q<=live[scan[11:0]];
   oldq<=live[oscan[11:0]];
   if(changed)live[addr]<=value;
 end
 `define COMMON .clk(clk),.reset(reset),.start(start),.collecting(collecting),.discard(discard),.retire(retire),.changed(changed),.start_gen(16'd1),.live_gen(16'd1),.retire_gen(16'd1),.display_valid(display),.display_gen(16'd1),.mx_192(1'b0),.cancel(1'b0),.read_req(1'b0),.read_gen(16'd1),.read_addr(18'd0)
 nes_mixed_snapshot1067 #(.SHARE_CLEAN(1),.WIDTH(12)) dut(`COMMON,.scan_addr(scan),.scan_data(q),.store_addr({1'b0,addr}),.store_data(value),.can_start(ok),.conflict(conflict));
 control1375 #(.SHARE_CLEAN(1),.WIDTH(12)) old(`COMMON,.scan_addr(oscan),.scan_data(oldq),.can_start(oldok));
 task tick; #1;clk=1;#1;clk=0; endtask
 task verify;
   for(integer j=0;j<4096;j++)if(dut.shadow[j]!==live[j])$fatal(1,"mirror %d",j);
 endtask
 integer elapsed,wr,prev,stamp;
 reg [39:0] vec[0:4095];
 initial begin
   $readmemh("STORES_FILE",vec);
   tick();reset=0;repeat(4097)tick();
   if(!ok || !oldok)$fatal(1,"init");
   prev=vec[0][39:20]-1;
   for(integer i=0;i<4096;i++)begin
     if($isunknown(vec[i]) || vec[i][19:8]!==i[11:0])$fatal(1,"missing/bad store %d",i);
     stamp=vec[i][39:20];
     repeat(stamp-prev-1)tick();
     prev=stamp;
     {addr,value}=vec[i][19:0];changed=1;#1;
     if(ok)$fatal(1,"store admitted");
     tick();changed=0;#1;
     if(!ok)$fatal(1,"free write stalled");
   end
   verify();elapsed=0;
   while(!oldok && elapsed<4100)begin tick();elapsed++;end
   if(elapsed!=4097)$fatal(1,"old scan %d",elapsed);
   for(integer j=0;j<4096;j++)if(old.shadow[j]!==live[j])$fatal(1,"old data");
   start=1;tick();start=0;display=1;addr=4095;value=~live[4095];changed=1;tick();changed=0;#1;
   if(ok||dut.shadow[4095]===live[4095])$fatal(1,"lease");
   retire=1;tick();retire=0;display=0;
   repeat(4096)tick();
   if(ok)$fatal(1,"partial");
   value=8'h5a;changed=1;tick();changed=0;tick();
   if(ok)$fatal(1,"collision");
   tick();if(!ok)$fatal(1,"retry");verify();
   start=1;tick();start=0;collecting=1;addr=35;value=79;changed=1;tick();changed=0;
   repeat(4097)tick();
   if(!conflict||dut.held||!ok)$fatal(1,"sticky");
   verify();discard=1;tick();discard=0;collecting=0;tick();
   if(conflict||!ok)$fatal(1,"discard");
   start=1;tick();start=0;collecting=1;changed=1;tick();changed=0;
   repeat(37)tick();reset=1;tick();reset=0;collecting=0;
   repeat(4096)tick();if(ok)$fatal(1,"reset");
   tick();verify();if(!ok)$fatal(1,"full");
   $display("PASS stores1376 4096 real writes, tail 4097->0, freeze, retry, sticky conflict, STOP");
   $finish;
 end
endmodule
