module mixed_tile1067_tb #(parameter MAPPER=191);
 localparam BASE = MAPPER==191 ? 'h20000 : 'h2000;
 localparam LEN = MAPPER==191 ? 131072 : 262144;
 reg clk=0,reset=1,start=0,stop=0,valid=0,core=0,corrupt=0;
 wire arb_ready, mem_req,ram_req,cancel,rr,ri,rp,re;
 wire [21:0] mem_addr;
 wire [17:0] ra,reply_addr;
 wire [15:0] gen,reply_gen;
 wire [7:0] rq,byte_out,ram_write;
 wire [4:0] idx;
 wire out_valid,done,fault,plan_ready,can_start,drain;
 wire [12:0] scan;
 wire [18:0] bus;
 wire oe,we,drive;
 reg [7:0] chr[0:LEN-1], sram[0:8191],scan_data=0,q=0;
 reg [21:0] last=0;
 reg response=0;
 reg delay_reply=0, release_reply=0,physical_error=0;
 reg [15:0] frame=7;
 integer ticks=0,count=0,rom_reads=0,ram_reads=0;
 reg [47:0] rows=0;
 reg [111:0] alt=0;
 function automatic [7:0] pattern(input int a);
   return (a*17)^'h5d;
 endfunction
 always @(posedge clk)begin
   scan_data<=pattern(scan);
   if(!we && drive)sram[bus[12:0]]<=ram_write;
   response<=(mem_req && !delay_reply) || release_reply;
   if(mem_req)begin last<=mem_addr;q<=chr[mem_addr[17:0]];end
   if(ram_req && rr)ram_reads++;
   if(mem_req && !core)rom_reads++;
 end
 `ifdef TEST_M9K
 nes_mixed_snapshot1067 #(.WIDTH(MAPPER==191 ? 11 : 12),.BASE(BASE)) snap(
   .clk(clk),.reset(reset||stop),.changed(1'b0),.start(start),.collecting(1'b0),
   .discard(1'b0),.retire(1'b0),.start_gen(frame),.retire_gen(16'd0),.can_start(can_start),
   .scan_addr(scan),.scan_data(scan_data),.read_req(ram_req),.cancel(cancel),.read_addr(ra),.read_gen(gen),
   .ready(rr),.idle(ri),.response(rp),.error(re),.data(rq),.reply_addr(reply_addr),.reply_gen(reply_gen));
 `else
 nes_chr_snapshot snap(.clk(clk),.reset(reset||stop),.changed(1'b0),.changed_group(6'd0),.start(start),
   .collecting(1'b0),.discard(1'b0),.retire(1'b0),.start_gen(frame),.retire_gen(16'd0),.can_start(can_start),
   .scan_addr(scan),.scan_data(scan_data),.read_req(ram_req),.cancel(cancel),.read_addr(ra),.read_gen(gen),
   .ready(rr),.idle(ri),.response(rp),.error(re),.data(rq),.reply_addr(reply_addr),.reply_gen(reply_gen),
   .ram_addr(bus),.oe_n(oe),.we_n(we),.drive_data(drive),.write_data(ram_write),.ram_q(sram[bus[12:0]]));
 `endif
 nes_source_tile192 #(.EXTERNAL_PLAN(1)) tile(.clk(clk),.reset(reset),.stop(stop),.frame_owned(1'b1),
   .geometry_valid(1'b1),.frame_generation(frame),.source_ready(1'b1),.source_writing(1'b0),
   .captured_epoch(32'd3),.live_epoch(32'd3),.plan_valid(valid),.plan_ready(plan_ready),.plan_kind(2'd0),
   .plan_generation(frame),.plan_slot(10'd1),.plan_tag(14'd1),.plan_rows(rows),.plan_mask(8'hff),
   .plan_alt_mask(8'hff),.plan_alt_tags(alt),.qualified_slot(1'b1),.core_safe(1'b1),.core_request(core),
   .core_address(22'h600),.core_ready(arb_ready),.mem_ready(1'b1),.mem_request(mem_req),.mem_address(mem_addr),
   .mem_response(response),.mem_error(physical_error),.mem_response_address(last ^ corrupt),.mem_data(q),
   .chr_req(ram_req),.chr_cancel(cancel),.chr_addr(ra),.chr_gen(gen),.chr_ready(rr),.chr_idle(ri),
   .chr_reply(rp),.chr_error(re),.chr_q(rq),.chr_reply_addr(reply_addr),.chr_reply_gen(reply_gen),
   .out_ready(1'b1),.out_valid(out_valid),.out_data(byte_out),.out_index(idx),.done(done),.fault(fault),.drained(drain));
 task tick; #2;clk=1;#2;clk=0;#1;if(++ticks>150000)$fatal(1,"timeout");endtask
 task open_frame;
   while(!can_start)tick();start=1;tick();start=0;
 endtask
 task plan;
   while(!plan_ready)tick();valid=1;tick();valid=0;
 endtask
 initial begin
   $readmemh("chr.hex",chr);
   for(int i=0;i<8;i++) begin
     alt[i*14+:14]=BASE>>4;rows[i*6+:6]={i[2:0],i[2:0]};
   end
   tick();reset=0;open_frame();plan();
   while(!done)begin
     if(fault)$fatal(1,"unexpected fault after %d",count);
     if(out_valid)begin
       if(idx!==count[4:0] || byte_out!==(count%2 ? chr[24+count/2] : pattern(count/2)))
          $fatal(1,"byte %d got %h",count,byte_out);
       count++;
     end
     core=(ticks%3)==0;#1;if(core && mem_addr!=='h600)$fatal(1,"core priority");
     tick();
   end
   core=0;if(count!=16 || rom_reads!=8 || ram_reads!=8)$fatal;
   plan();while(!ram_req)tick();tick();stop=1;tick();stop=0;
   if(out_valid || done || fault)$fatal(1,"STOP published partial tile");
 `ifdef TEST_SHARED_OWNER
   // Abort an admitted ROM read, discard the plan, then change both its
   // generation and row key while the physical transaction is outstanding.
   open_frame();plan();delay_reply=1;while(!mem_req)tick();tick();
   stop=1;tick();stop=0;frame=8;rows[5:3]=5;core=0;#1;
   if(plan_ready || drain || arb_ready || out_valid || tile.rom_reply)$fatal(1,"early release");
   release_reply=1;tick();release_reply=0;
   if(tile.rom_reply || tile.core_response || out_valid)$fatal(1,"stale response");
   tick();delay_reply=0;
   if(fault || !drain)$fatal(1,"failed to drain");
   open_frame();plan();while(!done)begin if(fault)$fatal(1,"restart");tick();end
   stop=1;tick();stop=0;
 `endif
   open_frame();plan();while(!mem_req)tick();tick();corrupt=1;tick();corrupt=0;
   if(!fault)$fatal(1,"bad ROM reply accepted");
   $display("PASS mixed tile mapper=%0d 16 bytes ROM/RAM, priority, STOP and wrong tag",MAPPER);$finish;
 end
endmodule
