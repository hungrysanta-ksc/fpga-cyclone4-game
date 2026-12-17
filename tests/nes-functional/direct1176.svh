// SPDX-License-Identifier: MIT
reg [7:0] chr[0:131071],side_ram[0:136],real_mask=0;
reg polled=0;
integer polls=0,reads=0;
reg [15:0] lhs,rhs;
wire scanning,fetch;
always @(posedge host_clk)if(fetch)begin
 if(map_index!==(reads<768?reads:1535-reads))$fatal(1,"scan order");
 lhs<=previous[map_index];
 rhs<=current[map_index];
 reads++;
end
nes_direct1176 map(
 .clk(host_clk),.reset(reset),.stop(stop),.start(start),.owned(!stop),
 .epoch(16'd37),.base_gen(GEN-16'd2),.generation(GEN),.bank(GEN[0]),
 .scanning(scanning),.request(fetch),.index(map_index),.previous_word(lhs),.current_word(rhs),
 .begin_valid(map_begin),.begin_ready(map_begin_ready),.byte_valid(map_put),
 .byte_ready(map_byte_ready),.data(map_data),.length(map_length),.seal(map_seal),
 .complete(map_complete),.fault(map_error));
always @(posedge host_clk)if(map_begin&&map_begin_ready)begin
 if(reads!=1536||map_length!=(GEN==956?80:264))$fatal(1,"shape");
 $display("DIRECT gen=%0d scans=%0d claimed=%0d",GEN,reads,host_cycle-produce_at);
end
// DRIVER
initial if(STOP_CASE!=0)begin
 wait(GEN==957);
 if(STOP_CASE==2)wait(reads==900);
 else wait(map_reads==16);
 disable replay_bus;
 @(negedge host_clk);stop=1;#1000;
 if(ready||!raw_oe||!ctrl_oe||map_put||map_begin||map_seal||fetch||returned_at)
  $fatal(1,"STOP leak");
 repeat(12)@(negedge clk);
 if(display_lease||capture_owned||map.state!=0||ready)$fatal(1,"STOP pending");
 $display("PASS ABORT1171 bytes=%0d",map_reads);
 $finish;
end
// START
    while(host_cycle<origin+stage)@(negedge host_clk);
    if(host_cycle!=origin+stage||ready||map.state!=0)$fatal(1,"direct start");
    produce_at=host_cycle;
    start=1;
    fork
     begin @(negedge host_clk);start=0;end
     send_plans();
     replay_bus();
    join
