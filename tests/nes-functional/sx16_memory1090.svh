wire [18:0] RAM_ADDR,battery_addr,snapshot_addr;
wire [7:0] battery_out,sram_data;
wire battery_oe,battery_we,battery_drive,sram_drive,RAM_OE,RAM_WE,snapshot_we,snapshot_oe;
tri [7:0] RAM_DATA;
wire shadow_slot=core.shadow_slot, memory_ready=init_done, boot_hold=1'b0;
wire changed,ready,response,error;
wire [6:0] group_id;
wire [7:0] reply;
wire [17:0] returned;
wire [15:0] returned_gen;
reg [7:0] sx_memory[0:32767],image[0:16383];
reg [13:0] pattern_addr;
reg [17:0] query=0;
reg inject=0,start=0,seal=0,get_byte=0,cancel_read=0;
@MUX@
assign RAM_DATA=(!RAM_OE && RAM_WE)?(RAM_ADDR[15]?sx_memory[RAM_ADDR[14:0]]:image[RAM_ADDR[13:0]]):8'bz;
always @(posedge clk)begin
 if(mirror && (battery_drive || paused || (core.core.div_cpu>=6 && core.core.div_cpu<=12)))
   $fatal(1,"SRAM collision at %d",core.core.div_cpu);
 if(!RAM_WE)begin
   if(!RAM_OE || $isunknown(RAM_DATA))$fatal(1,"SRAM drive");
   if(RAM_ADDR[18:15]===4'hf)sx_memory[RAM_ADDR[14:0]]=RAM_DATA;
   else if(RAM_ADDR[18:14]===5'h1d)image[RAM_ADDR[13:0]]=RAM_DATA;
   else $fatal(1,"SRAM bounds");
 end
end
function automatic logic [7:0] sx_pattern(input int addr);
 return 8'(addr^(addr>>7)^(addr>>13));
endfunction
nes_chr_snapshot snapshot(.clk(clk),.reset(core_reset),.slot(slot),.changed(changed),.changed_group(group_id),
 .rendering(1'b0),.capture_end(seal),.start(start),.collecting(1'b0),.discard(1'b0),.retire(1'b0),
 .start_gen(16'd42),.retire_gen(16'd0),.scan_addr(scan_address),.scan_data(scan_byte),
 .read_req(get_byte),.cancel(cancel_read),.read_addr(query),.read_gen(16'd42),.ready(ready),
 .response(response),.error(error),.data(reply),.reply_addr(returned),.reply_gen(returned_gen),
 .ram_addr(snapshot_addr),.oe_n(snapshot_oe),.we_n(snapshot_we),.drive_data(sram_drive),
 .write_data(sram_data),.ram_q(RAM_DATA));
task automatic check_mirror;
 begin
  // The CPU has resumed. Hold off further pattern changes for the readback.
  force mem.ppumem_write=0;
  wait(snapshot.state==4 && !snapshot.dirty);
  @(negedge clk);start=1;@(negedge clk);start=0;seal=1;@(negedge clk);seal=0;
  for(int i=0;i<16384;i++)begin
   query=i;get_byte=1;
   do @(posedge clk);while(!ready);
   @(negedge clk);get_byte=0;
   do @(negedge clk);while(!response);
   if(error || reply!==sx_pattern(i) || returned!==i || returned_gen!==42)$fatal(1,"mirror %d got %h",i,reply);
  end
  query=16384;get_byte=1;do @(posedge clk);while(!ready);
  @(negedge clk);if(!response || !error)$fatal(1,"alias");
  query=0;do @(posedge clk);while(!ready);
  @(negedge clk);get_byte=0;cancel_read=1;
  repeat(5)begin @(negedge clk);if(response)$fatal(1,"stale reply");end
  release mem.ppumem_write;
  $display("PASS CHR 16384 bytes, battery 32768 bytes, bounds, cancel and SRAM exclusion");
 end
endtask
