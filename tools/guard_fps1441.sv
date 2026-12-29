// SPDX-License-Identifier: MIT
// Stall SETUP, interrupt a copy, and change the live page under a lease.
module checks;
 bit clk,reset,slot,changed,start,retire,discard,collecting;
 bit [15:0] generation;
 bit [5:0] group_id;
 bit [8:0] lookup;
 wire can_start,blank,we_n,conflict;
 wire [12:0] scan;
 wire [18:0] bus;
 wire [7:0] data;
 bit [7:0] live[0:8191],shadow[0:8191],q;
 integer writes=0;
 nes_chr_snapshot mirror(.clk(clk),.reset(reset),.slot(slot),.changed(changed),
  .changed_group(group_id),.start(start),.collecting(collecting),.discard(discard),
  .retire(retire),.start_gen(16'd11),.retire_gen(generation),
  .read_req(1'b0),.cancel(1'b0),.read_addr(18'd0),.read_gen(16'd0),
  .scan_addr(scan),.scan_data(q),.we_n(we_n),.ram_addr(bus),.write_data(data),
  .can_start(can_start),.blank_bg(blank),.bg_lookup(lookup),.ram_q(8'd0),.conflict(conflict));
 always @(posedge clk)begin
   q<=live[scan];
   if(!we_n)begin
     if(bus[18:13]!==6'h3a || mirror.held)$fatal(1,"wrong owner");
     shadow[bus[12:0]]<=data;
     writes++;
   end
 end
 task tick;#5;clk=1;#5;clk=0;endtask
 task refresh;
   for(int i=0;i<100000;i++)begin
     if(can_start)break;
     slot=i%9>2;tick();
   end
   if(!can_start)$fatal(1,"copy timeout");
   for(int t=0;t<512;t++)begin
     automatic bit zero=1;
     lookup=t;tick();
     for(int j=0;j<16;j++)begin
       if(shadow[t*16+j]!==live[t*16+j])$fatal(1,"bad shadow");
       if(live[t*16+j]!=0)zero=0;
     end
     if(blank!==zero)$fatal(1,"bad bit %d",t);
   end
 endtask
 task modify(input int addr,input byte val);
   live[addr]=val;changed=1;group_id=addr>>7;tick();changed=0;
 endtask
 initial begin
   reset=1;tick();reset=0;refresh();
   if(writes!=8192)$fatal(1,"bad init");
   for(int i=0;i<16;i++)begin
     modify(8176+i,1<<(i%8));refresh();
     modify(8176+i,0);refresh();
   end
   start=1;tick();start=0;collecting=1;
   modify(8191,1);lookup=511;tick();
   if(!conflict || !blank)$fatal(1,"lease not frozen");
   generation=10;retire=1;tick();retire=0;
   if(!mirror.held)$fatal(1,"stale release");
   discard=1;tick();discard=0;collecting=0;refresh();
   modify(0,1);slot=1;
   while(we_n || bus[12:0]!=15)tick();
   modify(0,0);refresh();
   modify(6,1);repeat(42)tick();
   reset=1;tick();reset=0;refresh();
   $display("PASS M5F slots, lanes, conflict, stale retirement, recopy and reset");$finish;
 end
 initial begin #15000000;$fatal(1,"timeout");end
endmodule
