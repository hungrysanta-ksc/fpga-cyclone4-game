// SPDX-License-Identifier: MIT
// Drive the lease inputs at capture/COMMIT boundaries. No invented E0 or
// generation: the two-clock handoff uses the live sink's validated SEAL.
 bit test_bad=0,flush_test=0;
 bit sys=0,capture=0,owned=0,exported=0,drain=1;
 always #23280 sys=~sys;
 bit [15:0] frame_gen=0;
 wire cold,overflow,commit,permitted,pending_next,waiting,can_export,failed;
 wire [15:0] owner,held_gen;
 wire stalled,old_permit,old_valid,old_retire,old_fault,old_plan_fault,covered;
 wire legacy_ack=!wr && rd && address==24'h006062 && din==1;
 integer released=0;
 nes_cold1246 handoff(.host_reset(reset),.host_clk(clk),.clk(sys),.reset(reset),.stop(stop||hold||flush_test),
   .abandon_hold(hold),.retired(dut.tr_retired||test_bad),.op(test_bad?8'd3:dut.tr_op),
   .generation(test_bad?16'd3:dut.tr_gen),
   .permitted(permitted),.cold(cold),.commit(commit),.owner(owner),.overflow(overflow));
 always @(posedge sys)if(commit)begin
   if(released==3 && owner==3 && held_gen==4)begin
     // Expected fault below. This stale receipt must not free the lease.
   end else if(owner!==held_gen || owner!==released+1 || !drain || failed)$fatal(1,"wrong owner");
   else released<=released+1;
 end
 nes_capture_lease201 after_fix(.clk(sys),.reset(reset),.stop(stop||hold||flush_test),
   .capture_begin(capture),.frame_owned(owned),.frame_generation(frame_gen),
   .geometry_valid(1'b1),.export_release(exported),.export_error(4'd0),
   .source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd1),
   .reader_drained(drain),.retire_commit(commit),.retire_generation(owner),
   .retire_permitted(permitted),.export_permitted(can_export),.pending_export(pending_next),
   .waiting_display(waiting),.captured_generation(held_gen),.fault(failed));
 // Optimistic 1245 control: no tile payload, all direct reads covered.
 nes_capture_lease201 before_fix(.clk(sys),.reset(reset),.stop(stop||hold||flush_test),
   .capture_begin(capture && frame_gen<2),.frame_owned(owned),.frame_generation(frame_gen),
   .geometry_valid(1'b1),.export_release(exported && frame_gen<=2),.export_error(4'd0),
   .source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd1),
   .reader_drained(1'b1),.retire_commit(old_retire),.retire_generation(16'd1),
   .lease_valid(old_valid),.retire_permitted(old_permit),.pending_export(stalled),.fault(old_fault));
 nes_local1220 old_plan(.clk(sys),.reset(reset),.stop(stop||hold||flush_test),.allow(old_valid),
   .pending(1'b0),.patch(1'b0),.dest(11'd0),.value(8'd0),.ref_wait(1'b0),.ref_live(1'b1),
   .display_ack(legacy_ack),.retire_permitted(old_permit),.ref_word(32'h80000000),
   .ref_gen(16'd1),.gen(16'd1),.plan_ready(1'b1),.tile_done(1'b1),.tv(1'b0),
   .pixels(8'd0),.ti(5'd0),.address(address),.read_n(rd),.write_n(wr),
   .covered(covered),.retire(old_retire),.fault(old_plan_fault));
 task automatic submit_frame;
   repeat(2)@(negedge sys);
   capture=1;@(negedge sys);capture=0;frame_gen++;owned=1;
   repeat(2)@(negedge sys);exported=1;@(negedge sys);exported=0;owned=0;
   repeat(8)@(negedge sys);
   if(!cold || !waiting || can_export || failed || overflow)$fatal(1,"export");
 endtask
 task automatic check_release;
   if(retired==1)begin
     if(!pending_next || !waiting || released!=0)$fatal(1,"early release");
     drain=1;
   end
   repeat(12)@(negedge sys);
   if(failed || overflow || released!=retired || pending_next)$fatal(1,"cold owner stuck");
   if(retired==1)begin
     if(!waiting || held_gen!=2 || can_export)$fatal(1,"dropped pending generation");
     submit_frame();
   end
   if(retired==3)begin
     repeat(35102)@(negedge sys);
     if(!can_export || waiting || !stalled || !covered || old_plan_fault || old_fault)
       $fatal(1,"bad cold control");
     $display("PASS1246 cold=3 deferred=1 direct_control_pending=1");
   end
 endtask

 task automatic bad_owner;
   submit_frame();drain=0;
   repeat(12)@(negedge clk);
   test_bad=1;@(negedge clk);test_bad=0;
   repeat(12)@(negedge sys);
   if(!waiting || !handoff.valid || failed || commit)$fatal(1,"not held");
   flush_test=1;repeat(8)@(negedge sys);drain=1;flush_test=0;
   repeat(12)@(negedge sys);
   if(!can_export || failed || waiting || handoff.valid || overflow)$fatal(1,"old receipt survived STOP");
   frame_gen=3;submit_frame();
   @(negedge clk);test_bad=1;@(negedge clk);test_bad=0;
   repeat(12)@(negedge sys);
   if(!failed || can_export || released!=3 || overflow)$fatal(1,"stale SEAL accepted");
   $display("GUARD1246 blocked_stop=1 wrong_generation=1");
 endtask
