// SPDX-License-Identifier: MIT
// Real MMC3 tile reader, ROM priority and shared aperture with pin stimuli.
`timescale 1ps/1ps
module map_aperture1164_tb;
 parameter integer PHASE_PS=0;
 parameter integer STOP_CASE=0;
 parameter integer BUS_REPLAY=0;
 parameter integer CHECK_HOST_TICKS=0;
 reg clk=0, host_clk=0, mem_clk=0;
 always #23280 clk=~clk;
 initial begin #(PHASE_PS); forever #5952 host_clk=~host_clk; end
 initial begin #(PHASE_PS); forever #2976 mem_clk=~mem_clk; end
 reg reset=1, stop=0, start=0;
 integer host_cycle=0, core_cycles=0, core_reads=0, tile_requests=0, tiles=0;
 integer produce_at=0, seal_at=0, ready_at=0, tile_at=0, tile_during_map=0, returned_at=0;
 reg [15:0] previous [0:767];
 reg [15:0] current [0:767];
 `ifdef PRIOR1170
 localparam [15:0] GEN=956;
 localparam integer HALF=40, TILE_COUNT=12, TILE_BYTES=320, WINDOWS=8, SEED=1693;
 `else
 localparam [15:0] GEN=957;
 localparam integer HALF=132, TILE_COUNT=13, TILE_BYTES=352, WINDOWS=4, SEED=1701;
 `endif
 reg [7:0] oracle [0:HALF-1], candidate [0:HALF-1];
 reg [1:0] kinds[0:12];
 reg [9:0] slots[0:12];
 wire [9:0] map_index;
 wire [10:0] reference_index;
 wire ready;
 wire map_begin, map_put, map_seal, map_complete, map_error, map_begin_ready, map_byte_ready;
 wire [11:0] map_length;
 wire [7:0] map_data;
 wire pair_valid=(host_cycle[1:0]!=0);
 `ifdef LIVE1166
 `include "live1166.svh"
 `else
 nes_map_chunk1164 map(.clk(host_clk),.reset(reset),.stop(stop),.start(start),
  .context_valid(1'b1),.epoch(16'd37),.previous_generation(16'd955),.generation(GEN),.target_bank(1'b1),
  .map_index(map_index),.pair_valid(pair_valid),
  .previous_word(previous[map_index]),.current_word(current[map_index]),
  .reference_index(reference_index),.reference_byte(oracle[reference_index]),.reference_valid(pair_valid),
  .begin_valid(map_begin),.length(map_length),.begin_ready(map_begin_ready),
  .byte_valid(map_put),.byte_data(map_data),.byte_ready(map_byte_ready),.seal(map_seal),
  .complete(map_complete),.reg_error(map_error));

 `endif
 reg plan_valid=0, end_valid=0;
 reg [1:0] plan_kind=0;
 reg [9:0] plan_slot=0;
 reg [13:0] plan_tag=0;
 wire plan_permit, tile_plan_ready;
 wire taken=plan_valid&&plan_permit&&tile_plan_ready;
 wire tv, tr, tile_fault, tile_done, drained, tile_busy;
 wire [7:0] tile_data;
 wire [4:0] tile_index;
 wire [5:0] tile_length;
 wire [1:0] tile_kind;
 wire [9:0] tile_slot;
 wire [15:0] tile_generation;
 wire mem_request, mem_ready, mem_response, mem_error, core_ready, core_response, core_error;
 wire [21:0] mem_address, mem_response_address, core_response_address;
 wire [7:0] core_data, rom_data, bg_word;
 wire core_request=core_ready && core_cycles%17==3;
 wire [21:0] core_address=22'h002000+22'(core_cycles%101);
 wire core_slot=core_cycles%13<8;
 nes_source_tile192 #(.EXTERNAL_PLAN(0)) source(
  .clk(clk),.reset(reset),.stop(stop),.frame_owned(!stop),.geometry_valid(!stop),.frame_generation(GEN),
  .hint(1'b0),.hint_tag(14'd0),.hint_mask(8'd0),.hint_ready(),.evt905(),
  .cap_start(1'b0),.cap_seal(1'b0),.cap_sample(1'b0),.cap_generation(GEN),
  .cap_address(18'd0),.cap_data(8'd0),.cap_release(stop),.cap_release_generation(GEN),
  .cap_ready(),.cap_sample_ready(),.page963(1'b0),.page_base963(11'd0),
  .source_ready(!stop),.source_is_rom(1'b1),.source_writing(1'b0),.captured_epoch(32'd37),.live_epoch(32'd37),
  .plan_short(1'b0),.plan_valid(plan_valid&&plan_permit),.plan_ready(tile_plan_ready),
  .plan_kind(plan_kind),.plan_generation(GEN),.plan_slot(plan_slot),.plan_tag(plan_tag),
`ifdef LIVE1166
  .plan_rows(plan_kind==2?48'd0:48'hff6b646d2240),.plan_mask(real_mask),
`else
  .plan_rows(plan_kind==2?48'd0:48'hfac688fac688),.plan_mask(plan_kind==2?8'd0:8'hff),
`endif
  .plan_alt_mask(8'd0),.plan_alt_tags(112'd0),
  .qualified_slot(core_slot),.core_safe(1'b1),.core_request(core_request),.core_address(core_address),
  .core_ready(core_ready),.core_response(core_response),.core_error(core_error),
  .core_response_address(core_response_address),.core_data(core_data),
  .mem_ready(mem_ready),.mem_response(mem_response),.mem_error(mem_error),.mem_response_address(mem_response_address),
  .bg_word(bg_word),.mem_data(rom_data),.mem_request(mem_request),.mem_address(mem_address),
  .out_valid(tv),.out_ready(tr),.out_data(tile_data),.out_index(tile_index),.out_length(tile_length),
  .out_kind(tile_kind),.out_slot(tile_slot),.out_generation(tile_generation),
  .busy(tile_busy),.done(tile_done),.fault(tile_fault),.drained(drained));

 function automatic [7:0] contents(input [21:0] a);
`ifdef LIVE1166
  contents=a[21]?chr[a[16:0]]:a[7:0]^a[13:6]^a[19:12]^8'hb3;
`else
  contents=a[7:0]^a[13:6]^a[19:12]^8'hb3;
`endif
 endfunction
 wire [21:0] psram_address;
 wire ce1,ce2,oe,we,bhe,ble;
 wire chip=ce1&&!ce2;
 wire [21:0] even_addr={psram_address[19:0],chip,1'b0};
 wire [15:0] modeled_rom;
 assign #70000 modeled_rom={contents(even_addr),contents(even_addr|22'd1)};
 nes_rom_physical #(.READ_CYCLES(16),.HOLD_SOURCE_IN_CHECK(1)) reader(
  .clk(clk),.mem_clk(mem_clk),.reset(reset),.check_mode(1'b0),.check_request(1'b0),.check_address(22'd0),
  .check_ready(),.check_response(),.check_response_address(),.check_data(),.rom_request(mem_request),
  .rom_address(mem_address),.bg_word(bg_word),.rom_ready(mem_ready),.rom_response(mem_response),
  .rom_error(mem_error),.rom_response_address(mem_response_address),.rom_data(rom_data),
  .psram_address(psram_address),.psram_1ce(ce1),.psram_2ce(ce2),.psram_oe(oe),.psram_we(we),
  .psram_bhe(bhe),.psram_ble(ble),.psram_data(modeled_rom));

 reg [23:0] address=0;
 reg read_n=1, write_n=1;
 reg [7:0] bus_in=0;
 wire is_map, is_obj, consume, consume_error, bulk_error, end_ready, sealed;
 wire [11:0] size;
 wire [31:0] token, retired_token;
 wire [9:0] first_slot;
 wire [15:0] generation;
 wire [7:0] raw_data, ctrl_data;
 wire raw_oe, raw_dir, ctrl_oe, ctrl_dir, command_error;
 nes_tile_bulk206 bulk(
  .nes_clk(clk),.host_clk(host_clk),.reset(reset),.active(1'b1),.stop(stop),.source_fault(tile_fault||map_error),
  .plan_valid(plan_valid),.plan_taken(taken),.plan_kind(plan_kind),.plan_slot(plan_slot),
  .plan_generation(GEN),.plan_permit(plan_permit),
  .tile_valid(tv),.tile_ready(tr),.tile_data(tile_data),.tile_index(tile_index),.tile_length(tile_length),
  .tile_kind(tile_kind),.tile_slot(tile_slot),.tile_generation(tile_generation),
  .end_valid(end_valid),.end_ready(end_ready),.end_generation(GEN),.token_seed(SEED),
  .chunk_ready(ready),.chunk_map(is_map),.chunk_length(size),.chunk_token(token),.chunk_kind(is_obj),
  .chunk_slot(first_slot),.chunk_generation(generation),
  .consume(consume),.consume_token(retired_token),.consume_error(consume_error),
  .address(address),.read_n(read_n),.write_n(write_n),.data_out(raw_data),.oe_n(raw_oe),.dir(raw_dir),
  .fault(bulk_error),.end_sealed(sealed),.sealed_generation(),.group1034(),.writer903(),.reader903(),
  .witness_host(),.witness_reject(),.map_begin(map_begin),.map_put(map_put),.map_seal(map_seal),
  .map_length(map_length),.map_generation(GEN),.map_data(map_data),
  .map_begin_ready(map_begin_ready),.map_byte_ready(map_byte_ready));
 nes_bulk_control194 control(.clk(host_clk),.reset(reset),.active(1'b1),.stop(stop),.fault(bulk_error),
  .chunk_ready(ready),.chunk_kind(is_obj),.chunk_length(size),.chunk_slot(first_slot),.chunk_generation(generation),
  .chunk_token(token),.address(address),.read_n(read_n),.write_n(write_n),.data_in(bus_in),
  .data_out(ctrl_data),.oe_n(ctrl_oe),.dir(ctrl_dir),.consume(consume),.consume_token(retired_token),
  .command_error(command_error));

 // Replay the verified CPU receipt through the production token consumer
 // and the existing capture ownership machinery, retaining the display lease.
 wire map_receipt=consume&&ready&&is_map&&retired_token==token;
 wire receipt_ready, receipt_nes, release_frame, display_lease, lease_error;
 wire [15:0] receipt_generation;
 reg started_capture=0, capture_owned=0;
 wire begin_cap=!started_capture&&tile_busy;
 nes_native_mailbox206 #(.WIDTH(16)) receipt(
  .src_clk(host_clk),.dst_clk(clk),.reset(reset||stop),
  .src_valid(map_receipt),.src_ready(receipt_ready),.src_data(generation),
  .dst_valid(receipt_nes),.dst_ready(1'b1),.dst_data(receipt_generation));
 nes_capture_lease201 lease(
  .clk(clk),.reset(reset),.stop(stop),.capture_begin(begin_cap),.frame_owned(capture_owned),
  .geometry_valid(capture_owned),.frame_generation(capture_owned?GEN:(GEN-1'b1)),
  .export_release(receipt_nes&&receipt_generation==GEN),.export_error(4'd0),
  .source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd37),
  .reader_drained(drained),.retire_commit(1'b0),.retire_generation(GEN),
  .release_frame(release_frame),.lease_valid(display_lease),.retire_permitted(),
  .export_permitted(),.waiting_display(),.fault(lease_error),.captured_generation(),.captured_epoch());
 always @(posedge clk)begin
  if(reset||stop)begin started_capture<=0;capture_owned<=0;end
  else begin
   if(begin_cap)begin started_capture<=1;capture_owned<=1;end
   if(release_frame)begin
    if(!capture_owned||!receipt_nes||receipt_generation!=GEN)$fatal(1,"unexpected release");
    capture_owned<=0;returned_at=host_cycle;
   end
   if(lease_error)$fatal(1,"lease error");
  end
 end

 reg [7:0] tile_result[0:511];
 integer tile_in=0, tile_out=0, map_reads=0, chunks=0, f, t;
 reg tile_end=0, saw_map=0, stopped=0;
 always @(posedge clk) if(!reset)begin
  core_cycles<=core_cycles+1;
  if(!stop && (tile_fault||core_error))$fatal(1,"ROM/tile fault");
  if(core_response)begin
   if(core_data!==contents(core_response_address))$fatal(1,"wrong CPU ROM response");
   core_reads++;
  end
  if(mem_request&&mem_ready&&mem_address[21])begin
   tile_requests++;
   if(produce_at!=0 && ready_at==0)tile_during_map++;
  end
  if(tv&&tr)begin tile_result[tile_in]=tile_data;tile_in++;end
  if(tile_done)tiles++;
 end
 always @(posedge host_clk) begin
  host_cycle++;
  if(!reset&&!stop&&(map_error||bulk_error||command_error||consume_error))$fatal(1,"host fault");
  if(reset==0&&stop==0&&!raw_oe&&!ctrl_oe)$fatal(1,"bus contention");
  if(sealed)tile_end<=1;
  if(map_complete)seal_at=host_cycle;
  if(ready&&is_map&&ready_at==0)ready_at=host_cycle;
  if(map_receipt&&!receipt_ready)$fatal(1,"lost capture receipt");
 end
 task automatic bus_read(input [23:0] location, output [7:0] result);
  @(negedge host_clk);address=location;read_n=0;
  repeat(6)@(negedge host_clk);
  if(location[22])begin
   if(raw_oe||!raw_dir)$fatal(1,"undriven aperture");
   result=raw_data;
  end else begin
   if(ctrl_oe||!ctrl_dir)$fatal(1,"undriven control");
   result=ctrl_data;
  end
  read_n=1;
  // Keep the original 8 SNES clocks per DMA byte (rounded up in host ticks).
  repeat(25)@(negedge host_clk);
 endtask
 task automatic bus_write(input [23:0] location, input [7:0] value);
  @(negedge host_clk);address=location;bus_in=value;write_n=0;
  repeat(7)@(negedge host_clk);write_n=1;repeat(7)@(negedge host_clk);
 endtask
 task automatic drain;
  reg [7:0] data, len1, len2;
  reg [31:0] saved, observed_token;
  integer n;
  bit map_owned;
  saved=token;map_owned=is_map;n=int'(size);
  $display("WINDOW map=%0d token=%0d bytes=%0d slot=%0d kind=%0d start=%0d",is_map,token,size,first_slot,is_obj,host_cycle-produce_at);
  bus_read('h006042,len1);bus_read('h006043,len2);
  for(int i=0;i<4;i++)begin
   bus_read('h006048+i,data);observed_token[i*8+:8]=data;
  end
  if({len2,len1}!=n||observed_token!=saved||generation!=GEN)$fatal(1,"descriptor mismatch");
  for(int i=0;i<n;i++)begin
   bus_read('h400800+i,data);
   if(map_owned)begin
    if(data!==(i<HALF?candidate[i]:oracle[i-HALF]))$fatal(1,"map payload index %0d",i);
    $fwrite(f,"%02x\n",data);map_reads++;
    if(STOP_CASE&&map_reads==16)begin
     @(negedge host_clk);address=24'h400810;read_n=0;stop=1;#1000;
     if(!raw_oe||!ctrl_oe||ready)$fatal(1,"STOP leaked published slot");
     stopped=1;read_n=1;
     return;
    end
   end else begin
    if(tile_out>=tile_in||data!==tile_result[tile_out])$fatal(1,"tile aperture byte");
    $fwrite(t,"%02x\n",data);
    tile_out++;
   end
  end
  if(map_owned)begin
   saw_map=1;
   while(host_cycle<ready_at+CHECK_HOST_TICKS)@(negedge host_clk);
  end
  else if(tile_at==0)tile_at=host_cycle;
  for(int i=0;i<4;i++)bus_write('h00604c+i,saved[i*8+:8]);
  bus_write('h006050,8'ha5);chunks++;
 endtask

 // Issue the actual 65816 descriptor, aperture and consume accesses at
 // their measured offsets from produce_at. Never wait for a late slot.
 task automatic replay_bus;
  integer fd, at, wr, count, seen;
  reg [23:0] addr;
  reg [7:0] value;
  fd=$fopen("host.txt","r");
  if(!fd)$fatal(1,"missing 65816 access trace");
  seen=0;
  while(!$feof(fd))begin
   count=$fscanf(fd,"%d %h %h %d\n",at,addr,value,wr);
   if(count!=4)$fatal(1,"bad 65816 access");
   while(host_cycle-produce_at<at)@(negedge host_clk);
`ifdef LIVE1166
   if(host_cycle-produce_at!=at||(!ready&&(wr||addr!='h6040||value!=0)))$fatal(1,"late slot %0d at %0d",seen,at);
   if(!wr&&addr=='h6040&&chunks==2&&seen>0&&!polled)begin
    polls++;
    if(value==1)polled=1;
   end
`else
   if(host_cycle-produce_at!=at||!ready)$fatal(1,"late slot %0d at %0d",seen,at);
`endif
   if(wr)begin
    bus_write(addr,value);
    if(addr==24'h006050)chunks++;
   end else begin
    address=addr;read_n=0;
    repeat(6)@(negedge host_clk);
    if(addr[22])begin
     if(raw_oe||!raw_dir||raw_data!==value)$fatal(1,"aperture mismatch %0d",seen);
     if(is_map)begin
      saw_map=1;map_reads++;
     end else begin
      if(tile_out>=tile_in||value!==tile_result[tile_out])$fatal(1,"tile replay mismatch");
      tile_out++;
     end
    end else if(ctrl_oe||!ctrl_dir||ctrl_data!==value)$fatal(1,"descriptor mismatch %0d at %0d addr=%h actual=%h want=%h",seen,at,addr,ctrl_data,value);
    read_n=1;
   end
   seen++;
  end
  $fclose(fd);
  repeat(12)@(negedge host_clk);
`ifdef LIVE1166
  if(seen!=TILE_BYTES+2*HALF+17*WINDOWS+polls||!polled||chunks!=WINDOWS||ready||!tile_end)$fatal(1,"incomplete 65816 trace");
  $display("POLL_COUNT %0d",polls);
`else
  if(seen!=684||chunks!=4||ready||!tile_end)$fatal(1,"incomplete 65816 trace");
`endif
 endtask

`ifdef LIVE1166
 initial if(STOP_CASE==2)begin
  wait(map.pos==200);
  @(negedge host_clk);
`ifdef EARLY1167
  if(map_complete||saw_map||map.claimed||ready)$fatal(1,"early publication during abort");
`else
  if(map_complete||saw_map||!map.claimed)$fatal(1,"expected partial transfer");
`endif
  stop=1;stopped=1;
 end
`endif
 initial begin:send_plans
  integer plan_fd, kind_value, slot_value, unused;
  wait(!reset);
`ifdef EARLY1167
  wait(approved);
`endif
  plan_fd=$fopen("plans.txt","r");if(!plan_fd)$fatal(1,"plans");
  for(int i=0;i<TILE_COUNT;i++)begin
`ifdef LIVE1166
   @(negedge clk);
   if($fscanf(plan_fd,"%d,%d,%d,%d\n",plan_kind,plan_slot,plan_tag,real_mask)!=4)$fatal(1,"live plan");
`else
   if($fscanf(plan_fd,"%d,%d,%d\n",kind_value,slot_value,unused)!=3)$fatal(1,"plans data");
   @(negedge clk);plan_kind=kind_value==0&&slot_value==0?2:2'(kind_value);
   plan_slot=10'(slot_value);plan_tag=plan_kind==2?14'd0:14'(200+i);
`endif
   plan_valid=1;
   do @(posedge clk);while(!taken);
   @(negedge clk);plan_valid=0;
   wait(tile_done||stop);
   if(stop)break;
  end
  $fclose(plan_fd);
  if(!stop)begin
   @(negedge clk);end_valid=1;
   do @(posedge clk);while(!end_ready&&!stop);
   @(negedge clk);end_valid=0;
  end
 end
 initial begin
`ifdef LIVE1166
  $readmemh("chr.hex",chr);
  $readmemh("burst.hex",burst);
`else
  $readmemh("previous.hex",previous);$readmemh("current.hex",current);
`endif
  $readmemh("expect.hex",oracle);$readmemh("candidate.hex",candidate);
  f=$fopen("bus.hex","w");if(!f)$fatal(1,"trace file");
  t=$fopen("tile.hex","w");if(!t)$fatal(1,"tile trace file");
  repeat(10)@(negedge clk);reset=0;
  // Start map production only when a tile already occupies the shared path.
`ifdef EARLY1167
  wait(tile_busy||stopped);
  if(!stopped)begin
`else
  wait(tile_busy);
`endif
  @(negedge host_clk);start=1;produce_at=host_cycle;
  @(negedge host_clk);start=0;
  if(BUS_REPLAY)replay_bus();
  else while(!(tile_end&&!ready&&saw_map)&&!stopped)begin
   @(negedge host_clk);
   if(ready)drain();
  end
`ifdef EARLY1167
  end
`endif
  $fclose(f);$fclose(t);
  if(STOP_CASE)begin
   if(!stopped||map_reads!=(STOP_CASE==2?0:16)||returned_at!=0)$fatal(1,"no STOP coverage or early return");
   repeat(12)@(negedge clk);
   if(!drained)$fatal(1,"physical request did not drain");
   @(negedge clk);stop=0;
   repeat(20)@(negedge host_clk);
`ifdef EARLY1167
   if(pending||map.finished||map.claimed)$fatal(1,"stale staged map");
`endif
   if(ready||consume||map_begin||map_complete||display_lease)$fatal(1,"stale context after STOP");
  end else if(!saw_map||map_reads!=2*HALF||tiles!=TILE_COUNT||tile_in!=TILE_BYTES||tile_out!=tile_in||
              !tile_end||tile_during_map==0||core_reads==0||tile_requests==0||
              returned_at==0||capture_owned||!display_lease)$fatal(1,"insufficient competition or missing receipt");
  $display("RESULT ready_delay=%0d seal_delay=%0d tile_reads=%0d core_reads=%0d tile_during=%0d spans_bytes=%0d tile_bytes=%0d chunks=%0d stop=%0d return_delay=%0d finish_delay=%0d",
           ready_at-produce_at,seal_at-produce_at,tile_requests,core_reads,tile_during_map,
           map_reads,tile_out,chunks,STOP_CASE,returned_at==0?0:returned_at-produce_at,host_cycle-produce_at);
  $display("PASS map_aperture1164");$finish;
 end
 initial begin #(BUS_REPLAY ? 64'd22000000000 : 64'd10000000000);$fatal(1,"bounded replay timeout");end
endmodule
