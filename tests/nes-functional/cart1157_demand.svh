// Replay cold tile plans on the live CPU and PPU bus with downstream always ready.
wire [7:0] worker_data;
wire [4:0] worker_index;
wire worker_valid,worker_done;
wire [19:0] offset;
int ordinal, issued, returned, delivered, batches, active_reads, elapsed, first_end;
reg [335:0] plans[0:PLAN_COUNT-1];
initial begin
PLAN_DATA
end
wire [335:0] plan=plans[ordinal];
wire [47:0] rows;
for(genvar r=0;r<16;r++)assign rows[3*r+:3]=plan[64+8*r+:3];
wire driving=tracking && !pause_req && !sleeping && !paused && !core_reset;
wire [15:0] work_gen;
nes_source_tile192 #(.EXTERNAL_PLAN(1)) worker(
 .clk(clk),.reset(core_reset),.stop(!driving),.frame_owned(1'b1),.geometry_valid(1'b1),
 .frame_generation(16'd1),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),
 .captured_epoch(32'd1),.live_epoch(32'd1),.chr_idle(1'b1),.chr_reply(1'b0),.chr_error(1'b0),
 .chr_addr(offset),.chr_gen(work_gen),.chr_ready(1'b0),.chr_q(8'd0),
 .plan_short(1'b0),.plan_valid(driving && !worker_done),
 .plan_generation(plan[15:0]),.plan_slot(plan[25:16]),.plan_tag(plan[47:32]),
 .plan_kind(plan[49:48]),.plan_mask(plan[63:56]),.plan_rows(rows),
 .plan_alt_mask(plan[327:320]),.plan_alt_tags(plan[319:192]),
 .qualified_slot(core.native_fill_slot),.core_safe(safe),
 .core_request(core_req),.core_address(core_key),.core_ready(core_ready),.core_response(core_reply),
 .core_error(core_error),.core_response_address(reply_key),.core_data(core_byte),
 .mem_ready(mem_ready),.mem_response(mem_reply),.mem_error(mem_error),.mem_data(mem_byte),
 .mem_address(mem_key),.mem_request(mem_request),
 .mem_response_address(physical_tag[21:20]==2?{physical_tag[21:4],physical_tag[0],physical_tag[3:1]}:physical_tag),
 .out_valid(worker_valid),.out_ready(1'b1),.out_index(worker_index),.out_data(worker_data),
 .done(worker_done),.fault(arb_fault),.drained(rom_idle));
wire [18:0] want={plan[46:32],worker_index[0],rows[3*worker_index[3:0]+:3]};
wire zero=plan[49:48]==2 || (plan[49:48]==1 && (worker_index>=16 || !plan[56+worker_index[3:1]]));
always @(posedge clk)begin
 if(!driving)begin
   ordinal<=0;issued<=0;returned<=0;delivered<=0;batches<=0;elapsed<=0;active_reads<=0;first_end<=0;
 end else begin
   elapsed<=elapsed+1;
   if(worker.arbiter.grant)begin
     if(core_req || !safe || !core.native_fill_slot || offset[19] || work_gen!=1)$fatal(1,"unsafe reuse");
     issued<=issued+1;
     if(core.core.scanline_ppu<240)active_reads<=active_reads+1;
   end
   if(worker.rom_reply)returned<=returned+1;
   if(worker_valid)begin
     if(worker_data!==(zero?8'd0:pattern[want]))$fatal(1,"tile mismatch %d %h",ordinal,want);
     delivered<=delivered+1;
   end
   if(worker_done)begin
     if(ordinal==PLAN_COUNT-1)begin
       if(!batches)first_end<=elapsed;
       batches<=batches+1;ordinal<=0;
     end else ordinal<=ordinal+1;
   end
   if(arb_fault || service_fault || returned>issued)$fatal(1,"traffic");
 end
end
