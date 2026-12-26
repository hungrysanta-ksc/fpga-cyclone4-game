// SPDX-License-Identifier: MIT
// Batch END, reader drain, capture reuse, display EA on independent clocks.
module snapshot1372_tb;
 bit clk,h,reset=1,changed,start,owned,drained=1,wr,seal,done,retire,rd;
 bit [15:0] gen=16'hfffe;
 bit [7:0] value;
 bit [15:0] crc;
 wire release_in,ack_ready,tx_valid;
 wire can_start,conflict,clean,lease204,retire_permitted204,retire_commit204,plan_closed204;
 wire export_ok,lease_fault,fault,wready,pvalid,reply,err,host_done,idle;
 wire [15:0] owner,retire_gen204;
 wire [12:0] scan;
 wire [7:0] data;
 reg [7:0] pattern=8'h31,q;
 always #5 clk=!clk;
 initial begin #PHASE;forever #1.31 h=!h;end
 always @(posedge clk)q<=pattern^scan[7:0];
 nes_mixed_snapshot1067 #(.WIDTH(12),.BASE(0)) snap(
   .clk(clk),.mx_192(1'b0),.reset(reset),.start(start),.changed(changed),.collecting(start),
   .discard(1'b0),.retire(RELEASE_EXPR),.start_gen(gen+16'd1),.retire_gen(retire_gen204),
   .can_start(can_start),.frame_unchanged(clean),.conflict(conflict),.scan_addr(scan),.scan_data(q),
   .read_req(rd),.cancel(1'b0),.read_addr(18'h345),.read_gen(gen),.idle(idle),
   .data(data),.response(reply),.error(err));
 nes_capture_lease201 lease(.clk(clk),.stop(1'b0),.reset(reset),.capture_begin(start),
   .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.export_release(release_in),
   .export_error(4'd0),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),
   .live_epoch(32'd3),.reader_drained(drained&&idle),.retire_commit(retire_commit204),
   .retire_generation(retire_gen204),.lease_valid(lease204),.retire_permitted(retire_permitted204),
   .export_permitted(export_ok),.captured_generation(owner),.fault(lease_fault));
 nes_plan_batch206 batch(.host_clk(h),.nes_clk(clk),.reset(reset),.stop(1'b0),.source_fault(1'b0),
   .active(1'b1),.write_valid(wr),.write_ready(wready),.write_data(value),.seal(seal),
   .seal_plans(5'd2),.seal_length(10'd10),.seal_crc(crc),.hint_ready(1'b1),.next_alt_row(3'd0),
   .retire(retire),.retire_done(host_done),.retire_permitted(retire_permitted204),
   .retire_commit(retire_commit204),.plan_closed(plan_closed204),.fault(fault),
   .lease_valid(lease204),.lease_generation(owner),.plan_valid(pvalid),.plan_ready(1'b1),
   .tile_done(done),.end_ready(1'b1),.end_generation(retire_gen204));
 wire [95:0] tx;
 wire [3:0] err_export;
 bit accept;
 // Respond with a legal, uniform input. Let the exporter reach WAIT_ACK
 // before EA on the new path. Never acknowledge a second display early.
 nes_native_export203 export_dut(.clk(clk),.reset(reset),
   .start_permitted(export_ok||drained&&idle),.discard_permitted(export_ok),
   .enable(export_ok||(lease204&&(plan_closed204||owned))),
   .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),
   .fine_receipt(1'b0),.clean_pages({8{clean}}),.chr_unchanged(clean),.patch_count(3'd0),
   .row_count(8'd224),.object_count(8'd42),.exception_count(8'd0),.group_count(6'd1),
   .palette_count(6'd1),.release_frame(release_in),.response(1'b1),.hit(1'b1),.data(64'd0),
   .tx_valid(tx_valid),.tx_ready(1'b1),.tx_data(tx),.error(err_export),
   .ack_valid(accept),.ack_accept(export_ok),.ack_generation(gen),.ack_ready(ack_ready));
 always @(negedge clk)if(!reset)begin
   if(err_export||(!export_ok&&release_in))$fatal(1,"premature release");
   if(tx_valid && tx[92:77]!==gen)$fatal(1,"export identity");
 end
 task automatic tick; @(negedge clk); endtask
 task automatic capture;
   wait(can_start); tick(); start=1;tick();start=0;gen++;owned=1;tick();
   if(can_start||!snap.held||conflict||clean)$fatal(1,"bad capture");
 endtask
 task automatic handoff;
   if(!export_ok)$fatal(1,"premature COMMIT");
   wait(export_dut.state==8 && ack_ready);tick();accept=1;tick();accept=0;
   wait(release_in);tick();tick();owned=0;tick();
   if(export_ok||!lease204||owner!=gen)$fatal(1,"display lease");
 endtask
 task automatic read_shadow(input [7:0] expected);
   rd=1;tick();rd=0;
   if(!reply||err||data!==(expected^8'h45))$fatal(1,"stale byte");
   tick();
 endtask
 task automatic send_byte(input [7:0] b);
   @(negedge h); if(!wready)$fatal(1,"no credit");
   wr=1;value=b;crc=batch.crc16(crc,b);
 endtask
 task automatic finish_plan;
   wait(wready);crc='1;
   send_byte('h80);send_byte(gen[7:0]);send_byte(gen[15:8]);
   send_byte(1);send_byte(0);send_byte(1);send_byte(0);
   send_byte('h83);send_byte(gen[7:0]);send_byte(gen[15:8]);
   @(negedge h);wr=0;seal=1;@(negedge h);seal=0;
   wait(pvalid);tick();repeat(8)tick();
   if(plan_closed204||!snap.held)$fatal(1,"released before tile");
   read_shadow(pattern);changed=1;pattern=pattern+1'b1;tick();changed=0;
   read_shadow(pattern-1'b1);
   drained=0;done=1;tick();done=0;wait(plan_closed204);repeat(12)tick();
   if(!snap.held||can_start||retire_permitted204)$fatal(1,"released before drain");
   drained=1;tick();repeat(4105)tick();
 endtask
 task automatic ack;
   @(negedge h);retire=1;@(negedge h);retire=0;
   wait(host_done);tick();if(!export_ok||lease204||plan_closed204)$fatal(1,"bad EA");
 endtask
 task automatic cold;
   reset=1;owned=0;repeat(6)tick();reset=0;repeat(6)tick();
   if(lease204||can_start||plan_closed204||snap.held)$fatal(1,"STOP");
   capture();handoff();read_shadow(pattern);
 endtask
 always @(negedge clk)if(!reset&&(fault||lease_fault))$fatal(1,"fault");
 initial begin #1500000;$fatal(1,"timeout");end
 initial begin
   cold();
   repeat(2)begin
     finish_plan();
     if(!lease204||export_ok||!plan_closed204)$fatal(1,"display lost");
     if(EARLY)begin
       if(!can_start)$fatal(1,"missed capture");
       capture();wait(export_dut.state==8 && ack_ready);repeat(32)tick();
       if(!snap.held||export_ok||snap.owner==owner)$fatal(1,"stale END");
       ack();if(!snap.held)$fatal(1,"EA released next");
     end else begin
       if(can_start)$fatal(1,"baseline released");
       ack();capture();
     end
     handoff();read_shadow(pattern);
   end
   finish_plan();if(EARLY)capture();
   cold();
   $display("PASS export1372 early=%0d phase=%0d drain owner wrap cold",EARLY,PHASE);
   $finish;
 end
endmodule
