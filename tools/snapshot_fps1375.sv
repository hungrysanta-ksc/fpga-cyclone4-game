// SPDX-License-Identifier: MIT
// Same ready opportunity on each side, before/during/after drained END.
// Clock instants outside 7:257 compressed except the complete shadow scan.
module dots1375_tb;
 bit clk,reset=1,active,fetch_owned,owned,hold_core,release_frame,changed,display_valid,retire,discard,rd;
 bit initialized=1,tap_ce=1;
 bit [8:0] scanline=7,cycle=256;
 wire [8:0] dot=cycle;
 bit [15:0] live_gen=16'hfffe,display_gen,retire_gen,read_gen;
 wire [1:0] eligible,take,conflict,ready,reply,error,same;
 wire [12:0] ptr[0:1];
 wire [7:0] data[0:1];
 bit [7:0] ram[0:1];
 bit [7:0] pattern=8'h53;
 always #1 clk=!clk;
 for(genvar i=0;i<2;i++)begin: gate
   wire snapshot_ready=eligible[i];
   wire ppu_ce=GATE_EXPR;
   wire start=FRAME_EXPR;
   assign take[i]=BEGIN_EXPR;
   always @(posedge clk)ram[i]<=pattern^ptr[i][7:0];
   if(i==0)begin: old_path
   baseline1374 #(.WIDTH(12),.BASE(0)) dut(
    .clk,.reset,.mx_192(1'b0),.changed,.start(take[i]),.collecting(active),.discard,.retire,
    .start_gen(live_gen+16'd1),.retire_gen,
    .can_start(eligible[i]),.conflict(conflict[i]),.scan_addr(ptr[i]),.scan_data(ram[i]),
    .read_req(rd),.cancel(1'b0),.read_addr(18'h345),.read_gen,.ready(ready[i]),
    .response(reply[i]),.error(error[i]),.data(data[i]),.frame_unchanged(same[i]));
   end else begin: new_path
   nes_mixed_snapshot1067 #(.WIDTH(12),.BASE(0),.SHARE_CLEAN(i)) dut(
    .clk,.reset,.mx_192(1'b0),.changed,.start(take[i]),.collecting(active),.discard,.retire,
    .start_gen(live_gen+16'd1),.live_gen,.display_gen,.display_valid,.retire_gen,
    .can_start(eligible[i]),.conflict(conflict[i]),.scan_addr(ptr[i]),.scan_data(ram[i]),
    .read_req(rd),.cancel(1'b0),.read_addr(18'h345),.read_gen,.ready(ready[i]),
    .response(reply[i]),.error(error[i]),.data(data[i]),.frame_unchanged(same[i]));
   end
 end
 task automatic tick;@(negedge clk);endtask
 task automatic edge_check(input bit [1:0] expected);
   #0;if(take!==expected)$fatal(1,"dot %d: %b want %b",cycle,take,expected);
 endtask
 task automatic fresh;
    reset=1;cycle=256;live_gen='hfffe;active=0;changed=0;display_valid=0;retire=0;repeat(3)tick();
    reset=0;repeat(4100)tick();edge_check(0);
    cycle=257;edge_check(3);tick();cycle=258;live_gen++;active=1;tick();
    if(same!=0)$fatal(1,"cold reused");
    active=0;display_valid=1;display_gen=live_gen;retire_gen=live_gen;cycle=257;
 endtask
 task automatic sample(input [15:0] key,input bit bad);
   #0;if(!ready[1])$fatal(1,"read not ready");
   rd=1;read_gen=key;tick();rd=0;
   if(!reply[1]||error[1]!=bad||(!bad && data[1]!=(pattern^8'h45)))$fatal(1,"key/byte");
   tick();
 endtask
 initial begin
   fresh();
   hold_core=1;edge_check(0);hold_core=0;tap_ce=0;edge_check(0);tap_ce=1;
   owned=1;edge_check(0);owned=0;fetch_owned=1;edge_check(0);fetch_owned=0;
   release_frame=1;edge_check(0);release_frame=0;
   scanline=8;edge_check(0);scanline=7;cycle=258;edge_check(0);cycle=257;
   edge_check(2);tick();cycle=258;live_gen++;active=1;
   if(!same[1])$fatal(1,"unchanged");
   sample(0,1);sample('hffff,0);
   retire=1;repeat(4)tick();retire=0;active=0;display_valid=0;tick();
   if(ready[1]||!gate[1].new_path.dut.held)$fatal(1,"EA gap");
   display_gen=live_gen;display_valid=1;sample('hffff,1);sample(0,0);
   fresh();retire=1;edge_check(2);tick();cycle=258;live_gen++;tick();
   if(!gate[1].new_path.dut.held)$fatal(1,"same edge END");
   fresh();changed=1;edge_check(0);tick();changed=0;pattern++;edge_check(0);
   retire=1;tick();retire=0;display_valid=0;cycle=256;repeat(4100)tick();
   cycle=257;edge_check(3);tick();cycle=258;live_gen++;display_gen=live_gen;display_valid=1;
   if(same!=0)$fatal(1,"dirty reused");
   sample(0,0);
   fresh();edge_check(2);tick();cycle=258;active=1;live_gen++;
   changed=1;retire=1;tick();retire=0;changed=0;tick();
   if(!conflict[1]||eligible[1])$fatal(1,"missed collision");
   active=0;display_valid=0;discard=1;tick();discard=0;repeat(4100)tick();
   if(!eligible[1]||conflict[1])$fatal(1,"discard rescan");
   fresh();edge_check(2);tick();fresh();
   $display("PASS dots1375 clean 0->1 dirty 0->0 scan 1->1 wrap stale concurrent conflict discard STOP");
   $finish;
 end
endmodule
