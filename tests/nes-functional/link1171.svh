// SPDX-License-Identifier: MIT
// Timing and data from one two-generation SNES trace. Only the monitor
// counters and stimulus change at the boundary. DUT state is retained.
reg [7:0] chr[0:131071],burst[0:291],side_ram[0:136],rx=0,real_mask=0;
reg valid=0,ingest=0,last_byte=0,approved=0,polled=0;
integer polls=0;
wire pending;
assign map_length=GEN==956 ? 80 : 264;
assign map_begin=pending&&approved;
nes_map_stream1166 map(
 .clk(host_clk),.reset(reset),.stop(stop),.start(ingest),.compact(GEN==956),
 .epoch(16'd37),.base_gen(GEN-16'd2),.generation(GEN),.bank(GEN[0]),
 .valid(valid),.rx(rx),.last(last_byte),
 .begin_valid(pending),.begin_ready(map_begin_ready),.byte_valid(map_put),
 .byte_ready(map_byte_ready),.data(map_data),.seal(map_seal),
 .complete(map_complete),.fault(map_error));
// DRIVER
initial begin #(64'd80000000000); $fatal(1,"link timeout gen=%d",GEN); end
initial if(STOP_CASE!=0)begin
 wait(GEN==957);
 if(STOP_CASE==2)wait(map.pos==200);
 else wait(map_reads==16);
 if(STOP_CASE==1)disable replay_bus;
 @(negedge host_clk);stop=1;#1000;
 if(ready||!raw_oe||!ctrl_oe||map_put||map_begin||map_seal||returned_at||
    (STOP_CASE==2 && (map.claimed||map_reads!=0)))$fatal(1,"STOP leak");
 repeat(12)@(negedge clk);
 if(display_lease||capture_owned||map.active||ready)$fatal(1,"STOP pending");
 $display("PASS ABORT1171 bytes=%0d",map_reads);
 $finish;
end
initial begin:drive
 integer fd,send_fd,total,side_count,i,when_at,dummy,value,show_at,ack_at,origin,first,prev,stage;
 integer base_reads,base_requests;
 $readmemh("chr.hex",chr);
 fd=$fopen("axis.txt","r");
 repeat(10)@(negedge clk);reset=0;
 @(negedge host_clk);origin=host_cycle;
 for(integer step=0;step<2;step++)begin
  GEN=956+step;
  if($fscanf(fd,"%d %d %d %d %d\n",side_count,first,stage,show_at,ack_at)!=5)$fatal(1,"axis");
  total=step?292:80;
  $readmemh($sformatf("burst%0d.hex",GEN),burst,0,total-1);
  base_reads=core_reads;base_requests=tile_requests;
  fork
   begin
    send_fd=$fopen($sformatf("side%0d.txt",GEN),"r");
    for(i=0;i<side_count*2;i++)begin
     if($fscanf(send_fd,"%d %h\n",when_at,value)!=2)$fatal(1,"side wire");
     while(host_cycle<origin+when_at)@(negedge host_clk);
     if(host_cycle!=origin+when_at)$fatal(1,"late wire");
     if(i<side_count)side_ram[i]=value;
     else if(side_ram[i-side_count]!==value[7:0])$fatal(1,"side mismatch");
    end
    $fclose(send_fd);
   end
   begin
    while(host_cycle<origin+first)@(negedge host_clk);
    if(host_cycle!=origin+first)$fatal(1,"late start");
    ingest=1;@(negedge host_clk);ingest=0;
    for(int j=0;j<total;j++)begin
     while(host_cycle<origin+first+256*(j+1))@(negedge host_clk);
     rx=burst[j];valid=1;last_byte=j==total-1;
     @(posedge host_clk);#1;valid=0;
    end
    while(host_cycle<origin+stage)@(negedge host_clk);
    if(!map.finished||map.claimed||ready||host_cycle!=origin+stage)$fatal(1,"staging");
    approved=1;produce_at=host_cycle;
    fork
     send_plans();
     replay_bus();
    join
   end
  join
  while(host_cycle<origin+show_at)@(negedge host_clk);
  if(!display_lease||tile_busy||capture_owned||ready||!tile_end||!saw_map||
     host_cycle!=origin+show_at||map_reads!=map_length||tile_out!=tile_in)$fatal(1,"display lease");
  while(host_cycle<origin+ack_at)@(negedge host_clk);
  @(negedge clk);
  while(!drained)@(negedge clk);
  if(host_cycle-origin-ack_at>256)$fatal(1,"retire beyond poll");
  prev=host_cycle-origin-ack_at;
  retire=1;@(negedge clk);retire=0;
  if(display_lease||lease_error||!returned_at)$fatal(1,"retire");
  $display("LINK gen=%0d returned=%0d rom=%0d core=%0d windows=%0d tile=%0d map=%0d side=%0d ready=%0d drain=%0d",GEN,returned_at-origin,tile_requests-base_requests,core_reads-base_reads,chunks,tile_out,map_reads,side_count,ready_at-produce_at,prev);
  approved=0;polled=0;polls=0;saw_map=0;tile_end=0;
  tile_in=0;tile_out=0;chunks=0;map_reads=0;returned_at=0;ready_at=0;
 end
 $fclose(fd);
 $display("PASS LINK1171");
 $finish;
end
endmodule
