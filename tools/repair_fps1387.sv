// SPDX-License-Identifier: MIT
// Same producer/reader boundary, feeding the actual one-group receipt logic.
module repair1387;
 bit clk,reset,changed,start,collecting,discard,retire,read_req,cancel;
 bit [15:0] live_gen,display_gen,retire_gen,read_gen;
 bit [17:0] read_addr;
 bit [12:0] store_addr;
 bit [7:0] store_data,scan_data;
 bit [7:0] mem[0:4095];
 wire [12:0] scan_addr;
 wire can_start,conflict,ready,response,error;
 wire [7:0] data;
 wire capture_begin611=start,snapshot_ready=can_start,chr_changed=changed;
 wire native_release_frame=discard,native_geometry_valid=!discard;
 wire [3:0] native_export_error=0;
 wire [5:0] changed_group=store_addr[12:7];
 wire fine_receipt;wire [7:0] clean_pages;
 // INSERT_RECEIPT
 nes_mixed_snapshot1067 #(.WIDTH(12),.SHARE_CLEAN(1),.REPAIR1387(1),.BASE(0)) dut(
  .mx_192(1'b0),.clk,.reset,.changed,.start,.collecting,.discard,.retire,.start_gen(live_gen+16'd1),.retire_gen,
  .can_start,.conflict,.scan_addr,.scan_data,.read_req,.cancel,.read_addr,.read_gen,.ready,.response,.error,.data,
  .live_gen,.display_gen,.display_valid(1'b1),.store_addr,.store_data,.repair1387({!several1386 && (|dirty1373),group1386}));
 always #1 clk=!clk;
 always @(posedge clk)begin
   scan_data<=mem[scan_addr];
   if(changed)mem[store_addr]<=store_data;
 end
 task automatic tick;@(negedge clk);endtask
 task automatic await_ready(input int n);
   integer count;
   count=0;
   while(!can_start && count<4200)begin tick();count++;end
   if(count!=n || !can_start)$fatal(1,"repair latency %0d expected %0d",count,n);
 endtask
 task automatic admit;
   #0;if(!can_start)$fatal(1,"early");
   start=1;tick();start=0;live_gen++;display_gen=live_gen;
   retire_gen=live_gen;read_gen=live_gen;tick();
   for(int j=0;j<4096;j++)begin
     if(dut.shadow[j]!==mem[j])$fatal(1,"stale byte %0d",j);
   end
 endtask
 task automatic put(input int a);
   store_addr=a;store_data=mem[a]^8'h9b;changed=1;tick();changed=0;#0;
 endtask
 task automatic close_reader;
   retire_gen=live_gen-1'b1;retire=1;tick();
   if(!dut.held || can_start)$fatal(1,"stale retirement");
   retire_gen=live_gen;tick();retire=0;#0;
 endtask
 initial begin
   for(int j=0;j<4096;j++)mem[j]=j[7:0]^8'hac;
   reset=1;repeat(3)tick();reset=0;#0;await_ready(4097);admit();
   for(int i=0;i<32;i++)begin
     for(int j=0;j<32;j++)put(128*i+32*(i%4)+j);
     read_addr=128*i+32*(i%4);
     read_req=1;tick();read_req=0;
     if(!response||error||data!==(mem[read_addr]^8'h9b))$fatal(1,"mutated before END");
     tick();close_reader();await_ready(129);admit();
     if(!fine_receipt || clean_pages!=i)$fatal(1,"missing group");
   end
   put(1024);put(1152);close_reader();await_ready(4097);admit();
   put(0);retire=1;put(4095);retire=0;#0;await_ready(4097);admit();
   put(384);close_reader();repeat(128)tick();put(511);put(3420);
   await_ready(2);admit();
   put(345);discard=1;tick();discard=0;#0;await_ready(4097);admit();
   if(fine_receipt || clean_pages!=0)$fatal(1,"discard did not force full");
   put(258);close_reader();repeat(67)tick();reset=1;tick();reset=0;#0;await_ready(4097);admit();
   if(fine_receipt || clean_pages!=0)$fatal(1,"cold restart");
   $display("PASS repair1387 32 groups 4097->129 byte compare overlap collision discard cold");
   $finish;
 end
endmodule
