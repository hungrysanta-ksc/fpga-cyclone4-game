// SPDX-License-Identifier: MIT
// Clock the production native exporter and display lease across a generation wrap.
`timescale 1ns/1ps
module input_lease1192_tb;
 reg clk=0, reset=1, capture_begin=0, owned=0, drained=1;
 reg ack=0, retire=0, source_writing=0, ready=1;
 reg [15:0] gen=16'hfffe, retire_gen=0, ack_gen=0;
 wire [15:0] display_gen;
 wire waiting, pending, permitted, retire_ok, raw_valid, fault, release_orig, exported, detached;
 wire [3:0] error,state;
 wire query, valid;
 wire [95:0] record;
 wire old_display=pending||(exported&&!permitted);
 wire display_valid=raw_valid&&(!detached||old_display);
 wire independent_collector;
 assign independent_collector=$test$plusargs("independent_collector");
 wire admit=permitted||(independent_collector?(display_valid&&!pending):drained);
 wire allow_commit=(detached&&!old_display)||permitted;
 reg response=0;
 always #5 clk=~clk;
 always @(posedge clk) response<=query;
 nes_capture_lease201 owner(.clk(clk),.reset(reset),.stop(1'b0),.capture_begin(capture_begin),
  .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.export_release(exported),
  .export_error(error),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(source_writing),.live_epoch(32'd7),
  .reader_drained(drained&&(!detached||old_display)),.retire_commit(retire),.retire_generation(retire_gen),
  .release_frame(release_orig),.retire_permitted(retire_ok),.lease_valid(raw_valid),.export_permitted(permitted),
  .captured_generation(display_gen),.captured_epoch(),.waiting_display(waiting),.pending_export(pending),.fault(fault));
 nes_native_export203 exporter(.clk(clk),.reset(reset),.cancel(fault||source_writing),.detached(detached),
  .enable(permitted||(display_valid&&owned)),.start_permitted(admit),.discard_permitted(permitted),
  .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.patch_count(3'd0),
  .row_count(8'd224),.object_count(8'd0),.exception_count(8'd0),.group_count(6'd1),.palette_count(6'd1),
  .release_frame(exported),.query(query),.query_kind(),.query_index(),.query_generation(),.response(response),
  .hit(1'b1),.data(64'd0),.tx_valid(valid),.tx_ready(ready),.tx_data(record),.ack_valid(ack),
  .ack_accept(allow_commit),.ack_generation(ack_gen),.ack_ready(),.observe_state177(state),.busy(),.error(error));
 task step;
  begin @(negedge clk); end
 endtask
 task cold;
  begin reset=1;ack=0;retire=0;capture_begin=0;owned=0;drained=1;source_writing=0;ready=1;
   gen=16'hfffe;step();step();reset=0;step();
   if(fault||pending||waiting||detached||display_valid||state!=0)$fatal(1,"cold reset");
  end
 endtask
 task capture;
  begin capture_begin=1;step();capture_begin=0;gen=gen+1'b1;owned=1;end
 endtask
 task await_end;
  begin
   while (!(valid&&state==7))step();
   ready=0;repeat(9)begin step();if(exported||query)$fatal(1,"END backpressure");end
   ready=1;step();
   if(!exported||!detached||!release_orig||error!=0)$fatal(1,"END detach");
  end
 endtask
 task give_d3;
  begin ack_gen=gen;ack=1;step();ack=0;
   if(state!=9||!valid||record[76:64]!=3||record[92:77]!=gen)$fatal(1,"D3 COMMIT");
   step();step();if(detached||exported||state!=0||fault)$fatal(1,"duplicate return or bad drain");
  end
 endtask
 task start_previous;
  begin cold();capture();await_end();step();owned=0;
   if(!waiting||pending||display_valid||display_gen!=16'hffff)$fatal(1,"pre-commit visibility");
   give_d3();if(!display_valid||!retire_ok)$fatal(1,"previous display lease");
  end
 endtask
 task prepare_next;
  begin capture();drained=0;
   if(independent_collector)begin
    await_end();
    if(retire_ok||!display_valid)$fatal(1,"old reader did not retain ownership");
    drained=1;#1;
   end else begin
    repeat(8)begin step();if(state!=0)$fatal(1,"reader overlap");end
    drained=1;await_end();
   end
   if(!display_valid||display_gen!=16'hffff||allow_commit)$fatal(1,"old owner on release pulse");
  end
 endtask
 task old_ea;
  begin retire_gen=16'hffff;retire=1;step();retire=0;end
 endtask
 initial begin
  start_previous();prepare_next();step();owned=0;
  if(!pending||!retire_ok||display_gen!=16'hffff||allow_commit)$fatal(1,"pending");
  ack_gen=16'hffff;ack=1;step();ack=0;
  if(state!=8||fault)$fatal(1,"stale D3");
  old_ea();
  if(!waiting||pending||display_valid||display_gen!=0||!allow_commit)$fatal(1,"promotion");
  give_d3();retire_gen=0;retire=1;step();retire=0;if(fault||waiting)$fatal(1,"retirement");
  start_previous();prepare_next();old_ea();owned=0;
  if(fault||display_gen!=0||pending||display_valid)$fatal(1,"coincident END/old EA");
  give_d3();
  start_previous();prepare_next();step();owned=0;ack_gen=gen;ack=1;step();ack=0;
  if(state!=10||error!=6||!pending||display_gen!=16'hffff)$fatal(1,"premature COMMIT");
  start_previous();prepare_next();step();owned=0;retire_gen=0;retire=1;step();retire=0;
  if(!fault||display_valid)$fatal(1,"wrong EA");
  if($test$plusargs("strict_successor"))begin
   start_previous();gen=16'd9;capture();await_end();step();owned=0;
   if(!fault||display_valid||pending)$fatal(1,"out-of-order successor");
  end
  start_previous();prepare_next();step();owned=0;source_writing=1;#1;
  if(display_valid)$fatal(1,"source mutation");step();if(!fault)$fatal(1,"lost source not sticky");
  start_previous();prepare_next();step();owned=0;cold();capture();await_end();step();owned=0;give_d3();
  $display("PASS1192 real exporter/lease old EA, premature/stale D3, END backpressure, simultaneous handoff, epoch fault, wrap, STOP/cold restart");$finish;
 end
 initial begin repeat(200000)step();$fatal(1,"timeout");end
endmodule
