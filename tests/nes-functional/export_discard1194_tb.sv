// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module export_discard1194_tb;
 reg clk=0;always #5 clk=!clk;
 reg reset=1,stop=0,enabled=0,early=0,owned=0,valid=0,begin_capture=0;
 reg retire=0,manual_release=0,compare=0,ack=0,tx_ready=1;
 reg [15:0] gen=0,retiring=0;reg [5:0] groups=1,palettes=1;
 wire lease,permission,release_source,release_frame,release_old,lease_fault,pending,waiting;
 wire [15:0] lease_gen;
 wire query,q_old,staged,s_old,send,send_old;
 wire [2:0] kind,k_old;wire [12:0] index,i_old;wire [15:0] query_gen,gen_old;
 wire [95:0] packet,p_old;wire [3:0] error,err_old,state,state_old;
 reg response=0;reg [63:0] value=0;
 integer compared=0,partial=0,declared=0,normal_begin=0,commits=0,aborts=0;
 wire run_reset=reset||stop;
 nes_capture_lease201 ownership(.clk(clk),.reset(reset),.stop(stop),.capture_begin(begin_capture),
  .frame_owned(owned),.geometry_valid(valid),.frame_generation(gen),.export_release(release_frame||manual_release),
  .export_error(error),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),
  .live_epoch(32'd7),.reader_drained(1'b1),.retire_commit(retire),.retire_generation(retiring),
  .release_frame(release_source),.lease_valid(lease),.retire_permitted(),.export_permitted(permission),
  .captured_epoch(),.captured_generation(lease_gen),.pending_export(pending),.waiting_display(waiting),.fault(lease_fault));
`define PORTS .clk(clk),.reset(run_reset),.enable(enabled),.start_permitted(permission||lease),.discard_permitted(permission),.early_capture(early),.frame_owned(owned),.geometry_valid(valid),.frame_generation(gen),.row_count(8'd224),.object_count(8'd0),.exception_count(8'd0),.group_count(groups),.palette_count(palettes),.patch_count(3'd0),.response(response),.hit(response),.data(value),.tx_ready(tx_ready),.ack_valid(ack),.ack_accept(1'b1),.ack_generation(gen),.cancel(1'b0)
 nes_native_export203 #(.MAX_CYCLES(8192)) dut(`PORTS,
  .release_frame(release_frame),.query(query),.query_kind(kind),.query_index(index),.query_generation(query_gen),
  .tx_valid(send),.tx_data(packet),.ack_ready(),.observe_state177(state),.busy(),.detached(staged),.error(error));
 export_pre1194 #(.MAX_CYCLES(8192)) ref_export(`PORTS,
  .release_frame(release_old),.query(q_old),.query_kind(k_old),.query_index(i_old),.query_generation(gen_old),
  .tx_valid(send_old),.tx_data(p_old),.ack_ready(),.observe_state177(state_old),.busy(),.detached(s_old),.error(err_old));
 always @(posedge clk)begin
   response<=query;
   value<=kind==0 ? {51'd0,index}:64'd0;
   if(compare && !run_reset)begin
     if({query,send,release_frame,staged,state,error}!=={q_old,send_old,release_old,s_old,state_old,err_old} ||
       (query && {kind,index,query_gen}!=={k_old,i_old,gen_old}) || (send && packet!==p_old))
       $fatal(1,"clean handshake difference at exporter state %0d",state);
     compared++;
   end
   if(!run_reset && send && tx_ready && packet[95:93]==7)begin
     case(packet[76:64])
       0:if(packet[63:48]==16'h2237)partial++;else if(packet[63:48]==16'h2234)normal_begin++;else $fatal(1,"bad header");
       5:declared++;
       3:commits++;
       2:begin
         if(packet[92:77]!=gen || packet[3:0]!=2)$fatal(1,"wrong discard");
         aborts++;
       end
       default:;
     endcase
   end
 end
 task tick;@(negedge clk);endtask
 task clean_reset;
   compare=0;reset=1;stop=0;enabled=0;early=0;owned=0;valid=0;begin_capture=0;
   retire=0;manual_release=0;ack=0;tx_ready=1;groups=1;palettes=1;gen=0;
   repeat(3)tick();reset=0;tick();
 endtask
 task start_next;
   begin_capture=1;tick();begin_capture=0;gen=gen+1'b1;
 endtask
 task previous_display;
   start_next();owned=1;valid=1;manual_release=1;tick();
   manual_release=0;owned=0;valid=0;
   if(!lease || permission || lease_gen!=1 || lease_fault)$fatal(1,"old lease setup");
 endtask
 task discard(input bit bad_count,input bit stop_instead);
   integer na;na=aborts;
   clean_reset();previous_display();start_next();early=1;enabled=1;groups=3;
   while(!(send && packet[95:93]==0))tick();
   tx_ready=0;early=0;owned=1;valid=bad_count;palettes=bad_count?0:1;
   repeat(8200)begin
     tick();
     if(query || send || release_frame || lease_fault || !lease || !waiting || pending || lease_gen!=1 || error)
       $fatal(1,"invalid successor disturbed old lease");
   end
   tx_ready=1;
   if(stop_instead)begin
     stop=1;repeat(3)tick();
     if(lease || waiting || pending || staged || send || lease_fault || !release_source)$fatal(1,"STOP state");
     early=0;owned=0;valid=0;enabled=0;stop=0;tick();
     if(!permission || error || aborts!=na)$fatal(1,"STOP did not reset exporter");
   end else begin
     retire=1;retiring=1;tick();retire=0;tick();
     if(!release_frame || !send || packet[76:64]!=2 || error!=2 || lease_fault)$fatal(1,"missing deferred ABORT");
     tick();owned=0;valid=0;enabled=0;repeat(3)tick();
     if(lease || waiting || pending || lease_fault || aborts!=na+1 || !permission)$fatal(1,"bad discard retirement");
   end
 endtask
 task clean_frame(input bit use_prefix);
   integer p0,d0,b0,c0;p0=partial;d0=declared;b0=normal_begin;c0=commits;
   clean_reset();compare=1;start_next();enabled=1;early=1;
   groups=1;repeat(4)tick();
   if(use_prefix)begin
     groups=2;repeat(150)tick();groups=3;repeat(60)tick();
   end
   early=0;owned=1;valid=1;
   while(!release_frame)tick();
   tick();owned=0;valid=0;groups=1;palettes=0;
   if(lease_fault||!lease || !staged)$fatal(1,"clean END");
   ack=1;tick();ack=0;repeat(3)tick();
   if(commits!=c0+1 || declared!=d0+use_prefix || partial!=p0+use_prefix ||
      normal_begin!=b0+!use_prefix || error || lease_fault)$fatal(1,"bad clean commit");
 endtask
 initial begin
   discard(0,0);discard(1,0);discard(0,1);clean_frame(0);clean_frame(1);
   if(compared<1800)$fatal(1,"incomplete differential");
   $display("PASS1194 invalid successor retained previous EA, delayed ABORT, STOP and clean prefix/full-header differential %0d clocks",compared);
   $finish;
 end
 initial begin #1000000;$fatal(1,"timeout");end
endmodule
