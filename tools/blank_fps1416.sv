// SPDX-License-Identifier: MIT
// Four master clocks per PPU dot. Actual write addresses and dots, no ROM data.
// The screen fixture is one complete, uniform forced-blank capture per case.
`timescale 1ps/1ps
module blank1416;
 bit clk, host, reset=1, ce, changed, abort_frame;
 bit [8:0] y,x;
 bit [5:0] group_id;
 wire [15:0] gen;
 wire cap,owned,ok,active,conflict,free,clean,fine,ready;
 wire [7:0] pages,rows,objs,excs;
 wire [5:0] groups,pals;
 wire [2:0] patches,kind;
 wire [12:0] idx;
 wire [15:0] qgen;
 wire query,resp,hit;
 wire [63:0] data;
 wire [95:0] tx,rx;
 wire valid,accept,rv,rr,fault;
 wire [3:0] err;
 wire drop;
 integer ticks,begin_at,end_at,frame,scenario,wait_at;
 bit negative,issue,retire;
 wire tile_request,tile_ready,tile_fault,tile_done,out_valid,snapshot_idle;
 wire [7:0] out_byte;
 integer emitted;
 // This is the ZERO command from the ARM trace. During conflict the
 // snapshot must stay unreadable through tile completion and retirement.
 nes_tile205 tiles(.clk(clk),.reset(reset),.stop(1'b0),
  .plan_valid(issue),.plan_ready(tile_ready),.lease_valid(owned && ok),
  .lease_generation(gen),.plan_generation(gen),.plan_short(1'b1),.plan_kind(2'd2),
  .plan_slot(10'd0),.plan_tag(14'd0),.plan_mask(8'd0),.plan_rows(48'd0),
  .plan_alt_tags(112'd0),.plan_alt_mask(8'd0),.mem_ready(ready),.mem_idle(snapshot_idle),
  .mem_response(1'b0),.mem_error(1'b0),.mem_request(tile_request),.out_ready(1'b1),
  .out_valid(out_valid),.out_data(out_byte),.done(tile_done),.fault(tile_fault));
 always @(posedge clk)begin
  if(reset)emitted<=0;
  else begin
   if(tile_fault || tile_request || (conflict && ready))$fatal(1,"unsafe CHR");
   if(out_valid)begin
    if(out_byte!==0)$fatal(1,"zero tile");
    emitted<=emitted+1;
   end
  end
 end
 always #23281 clk=~clk;
 always #5952 host=~host;
 always @(posedge clk)begin
   ticks<=ticks+1;
   if(cap)begin_at<=ticks;
   if(ce && y==232 && x==1)end_at<=ticks;
 end
 nes_chr_snapshot snap(.clk(clk),.reset(reset),.changed(changed),.changed_group(group_id),
   .start(cap),.collecting(active),.capture_end(ce && y==232 && x==1),.rendering(1'b0),
   .discard(drop),.retire(retire),.idle(snapshot_idle),.start_gen(gen+16'd1),.retire_gen(gen),
   .can_start(free),.conflict(conflict),.read_req(1'b0),.cancel(1'b0),
   .read_gen(16'd0),.read_addr(18'd0),.scan_data(8'd0),.ram_q(8'd0),
   .frame_unchanged(clean),.fine_receipt(fine),.clean_pages(pages),.ready(ready));
 nes_native_frame201 #(.TILE_QUERY(0)) src(
   .clk(clk),.reset(reset),.release_frame(drop),.ppu_ce(ce && (y!=7 || x!=257 || free)),
   .rom_fault(abort_frame),.snapshot_conflict(conflict),.scanline(y),.dot(x),
   .color(negative && y==80 && x==50?6'd1:6'd0),.emphasis(3'd0),
   .bg_low(1'b0),.bg_high(1'b0),.obj_low(1'b0),.obj_high(1'b0),.obj_valid(1'b0),
   .extra_sprites(1'b0),.bg_attribute(2'd0),.obj_attribute(11'd0),.obj_x(8'd0),
   .address_change(1'b0),.pattern_data(8'd0),.ppu_read(1'b0),.ppu_valid(1'b0),
   .logical_address(14'd0),.physical_address(22'd0),.scroll_v(15'd0),.scroll_t(15'd0),
   .fine_x(3'd0),.pattern_mode(3'd0),.display_mask(8'd0),.palette(192'd0),.scroll_access(1'b0),
   .query(query),.query_kind(kind),.query_index({1'b0,idx}),.query_generation(qgen),
   .response(resp),.hit(hit),.data(data),.capture_begin(cap),.owned(owned),
   .geometry_valid(ok),.active(active),.generation(gen),.row_count(rows),.group_count(groups),
   .object_count(objs),.exception_count(excs),.palette_count(pals),.patch_count(patches));
 nes_native_export203 ex(.clk(clk),.reset(reset),.enable(1'b1),.start_permitted(1'b1),
   .discard_permitted(1'b1),.frame_owned(owned),.geometry_valid(ok),.frame_generation(gen),
   @RECEIPT@
   .patch_count(patches),.row_count(rows),.group_count(groups),.object_count(objs),
   .exception_count(excs),.palette_count(pals),.release_frame(drop),
   .query(query),.query_kind(kind),.query_index(idx),.query_generation(qgen),
   .response(resp),.hit(hit),.data(data),.tx_valid(valid),.tx_ready(accept),.tx_data(tx),
   .ack_valid(1'b0),.ack_accept(1'b0),.ack_generation(16'd0),.error(err));
 nes_native_mailbox165 #(.WIDTH(96)) mb(.src_clk(clk),.dst_clk(host),.reset(reset),
   .src_valid(valid),.src_ready(accept),.src_data(tx),.dst_valid(rv),.dst_ready(rr),.dst_data(rx));
 nes_native_spi165 spi(.clk(host),.reset(reset),.phase(1'b0),.source_start(cap),.source_release(drop),
   .SPI_SS(1'b1),.SPI_SCK(1'b0),.SPI_MOSI(1'b0),.record_valid(rv),.record_ready(rr),
   .record_data(rx),.ack_ready(1'b1),.fault(fault));
 integer fd,n,ts,gg,ff,start_clock;
 task tick;@(negedge clk);endtask
 initial begin
   ticks=0;
   fd=$fopen("pins.txt","r");if(!fd)$fatal;
   for(scenario=0;scenario<5;scenario++)begin
     reset=1;changed=0;ce=0;negative=scenario==3;
     repeat(10)tick();reset=0;repeat(44000)tick();
     if(!free || !src.initialized)$fatal(1,"not initialized");
     begin_at=-1;end_at=-1;start_clock=ticks;
     n=$fscanf(fd,"%d %d %d\n",ff,ts,gg);frame=ff;
     for(int d=0;d<=232*341+1;d++)begin
       y=d/341;x=d%341;
       for(int j=0;j<4;j++)begin
         ce=j==0;
         changed=(n==3 && ff==frame && ts==d && j==0);
         if(changed)begin group_id=gg;n=$fscanf(fd,"%d %d %d\n",ff,ts,gg);end
         tick();
         if(j==0)begin y=(d+1)/341;x=(d+1)%341;end
       end
     end
     if(ts!=-1 || begin_at<0 || end_at-begin_at!=4*(232*341+1-7*341-257))$fatal(1,"stimulus");
     ce=0;changed=0;wait_at=ticks;
     while(!owned && ticks-wait_at<32)tick();
     if(!owned || rows!=224 || conflict!==(scenario<4))$fatal(1,"missing capture %b %b %d",owned,conflict,rows);
     if(conflict && ready)$fatal(1,"unsafe CHR read");
     if(negative && patches==0)$fatal(1,"missing patch");
     if(ok!==((@NEW@ && !negative) || scenario==4))$fatal(1,"grant %b errors %h groups %d raw %d",ok,src.errors,src.real_groups,patches);
     if(ok)begin
       if(src.real_groups || objs || excs || patches || pals!=1)$fatal(1,"pattern dependency");
       while(!spi.available && ticks-wait_at<4096)tick();
       if(!spi.available || !spi.has_header || err || fault || !spi.public_size)$fatal(1,"first offer");
       if(conflict && (spi.buffer[5][0] || spi.buffer[10] || (spi.buffer[11]&8)))$fatal(1,"stale receipt");
       $display("OFFER frame=%0d start=%0d capture=%0d pack=%0d bytes=%0d",frame,begin_at-start_clock,end_at-begin_at,ticks-end_at,spi.public_size);
       if(!tile_ready || free)$fatal(1,"lease");
       issue=1;tick();issue=0;
       repeat(48)tick();
       if(emitted!=16 || free)$fatal(1,"ZERO count/owner");
       retire=1;tick();retire=0;
       if(!free)$fatal(1,"retirement");
     end else begin
       tick();if(!drop || !err || valid || spi.available)$fatal(1,"bad discard");
       $display("DROP frame=%0d",frame);
     end
   end
   $display("PASS 1416 complete backdrop, patch rejection and first block");
   $finish;
 end
endmodule
