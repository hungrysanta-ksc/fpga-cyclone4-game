// SPDX-License-Identifier: MIT
// Matched admission opportunities. Time origin is the next scanline 7 dot 257.
// The END offsets are swept, not hardware samples.
module defer1385;
 bit clk,reset,changed,rd,discard,retire,display_valid;
 bit [1:0] busy;
 bit [15:0] gen[0:1],display_gen,retire_gen;
 bit [12:0] store_addr;
 bit [7:0] store_data,live[0:4095],ram[0:1];
 bit [17:0] read_addr;
 wire [12:0] ptr[0:1];
 wire [1:0] can,take,conflict,same,ready,response,error;
 wire [7:0] data[0:1];
 wire deferred;
 bit initialized=1,fetch_owned,owned,tap_ce=1,hold_core,uploading1377,release_frame;
 bit [8:0] scanline=7,cycle;
 wire [8:0] dot=cycle;
 always #1 clk=!clk;
 always @(posedge clk)if(changed)live[store_addr]<=store_data;
 for(genvar i=0;i<2;i++)begin: pair
   wire snapshot_ready=can[i],active=busy[i];
   wire ppu_ce=tap_ce && GATE_EXPR;
   wire start=FRAME_EXPR;
   assign take[i]=BEGIN_EXPR;
   always @(posedge clk) ram[i]<=live[ptr[i]];
   `define PORTS .clk,.reset,.changed,.start(take[i]),.collecting(active),.discard,.retire,.start_gen(gen[i]+16'd1),.live_gen(gen[i]),.display_gen,.display_valid,.retire_gen,.scan_addr(ptr[i]),.scan_data(ram[i]),.mx_192(1'b0),.can_start(can[i]),.conflict(conflict[i]),.frame_unchanged(same[i]),.store_addr,.store_data,.read_req(rd),.cancel(1'b0),.read_addr,.read_gen(display_gen),.ready(ready[i]),.response(response[i]),.error(error[i]),.data(data[i])
   if(i==0)begin: before_path
     prior1382 #(.WIDTH(12),.BASE(0),.SHARE_CLEAN(1)) dut(`PORTS);
   end else begin: after_path
     nes_mixed_snapshot1067 #(.WIDTH(12),.BASE(0),.SHARE_CLEAN(1)) dut(`PORTS,.deferred);
   end
   `undef PORTS
 end
 task automatic tick; @(negedge clk); endtask
 task automatic gate(input bit[1:0] exp);
    cycle=257;#0;
    if(take!==exp)$fatal(1,"admission %b expected %b",take,exp);
    tick();cycle=258;busy=busy|exp;
    for(int j=0;j<2;j++)if(exp[j])gen[j]++;
 endtask
 task automatic prime(input integer scene);
    reset=1;busy=0;display_valid=0;retire=0;changed=0;discard=0;rd=0;cycle=256;
    gen[0]='hfffe;gen[1]='hfffe;
    for(int j=0;j<4096;j++)live[j]=j^8'h5a;
    repeat(3)tick();reset=0;repeat(4100)tick();gate(3);
    busy=0;display_valid=1;display_gen='hffff;retire_gen=display_gen;tick();
    case(scene)
      STORES
    endcase
    if(conflict!==0)$fatal(1,"blank stores");
 endtask
 task automatic finish_read;
    retire=1;tick();retire=0;
 endtask
 task automatic verify_all;
    display_gen=0;display_valid=1;busy=0;tick();
    for(int j=0;j<4096;j++)begin
      if(ready!==3)$fatal(1,"ready");
      read_addr=j;rd=1;tick();rd=0;
      if(response!==3||error!==0||data[0]!==live[j]||data[1]!==live[j])$fatal(1,"mismatch %d",j);
      tick();
    end
 endtask
 task automatic paired(input integer scene,input integer offset);
    prime(scene);
    if(offset<0)begin
      finish_read();repeat(4097)tick();display_valid=0;gate(3);
    end else begin
      gate(2);
      if(!deferred||same[1])$fatal(1,"dirty start");
      retire_gen=0-2;finish_read();retire_gen=display_gen;
      rd=1;read_addr=store_addr;tick();rd=0;
      if(response!==3||error!==0||data[1]!==((store_addr[7:0])^8'h5a))$fatal(1,"older reader");
      repeat(offset-3)tick();
      finish_read();display_valid=0;
      repeat(4096)tick();
      if(!deferred||conflict!==0)$fatal(1,"premature join");
      tick();
      if(deferred||conflict!==0)$fatal(1,"late join");
      // Compress idle cycles to the next eligible line 7 for the control.
      busy[1]=1;gate(1);
    end
    if(same!==0||conflict!==0)$fatal(1,"wrong receipts");
    verify_all();
    $display("PAIR frame=%0d offset=%0d gates_saved=%0d bytes=4096",scene,offset,offset>0);
 endtask
 initial begin
   for(int s=0;s<3;s++)begin
     paired(s,-4098);paired(s,20000);paired(s,140000);
   end
   prime(1);gate(2);changed=1;tick();changed=0;if(!conflict[1])$fatal(1,"pending collision");
   prime(2);gate(2);finish_read();repeat(30)tick();changed=1;tick();changed=0;
   if(!conflict[1])$fatal(1,"copy collision");
   prime(1);gate(2);busy[1]=0;tick();if(!deferred||can[1])$fatal(1,"late");
   prime(2);finish_read();repeat(30)tick();gate(0);repeat(4100)tick();gate(3);verify_all();
   prime(1);gate(2);finish_read();repeat(100)tick();
   reset=1;tick();if(deferred||response||ready||conflict)$fatal(1,"stop");
   reset=0;display_valid=0;busy=0;repeat(4096)tick();if(can!==0)$fatal(1,"cold");
   tick();gate(3);verify_all();
   $display("PASS defer1385 immutable E9, overlap, collisions, cold and wrap");
   $finish;
 end
endmodule
