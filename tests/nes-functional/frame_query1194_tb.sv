// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module frame_query1194_tb;
 reg clk=0; always #5 clk=!clk;
 reg reset=1,clear=0,ce=0,query=0; reg [15:0] owner=1;
 reg [8:0] scan=0,dot=0; reg [2:0] kind=0; reg [13:0] address=0;
 reg event_on=0,commit=0;reg [7:0] rowno=0;reg [63:0] event_word=0;
 wire ready,response,hit,owned;wire [15:0] gen;wire [63:0] data;
 nes_native_frame201 frame(.clk(clk),.reset(reset),.release_frame(clear),.ppu_ce(ce),
  .rom_fault(1'b0),.scanline(scan),.dot(dot),.color(6'b0),.emphasis(3'b0),
  .bg_low(1'b0),.bg_high(1'b0),.obj_low(1'b0),.obj_high(1'b0),.obj_valid(1'b0),
  .extra_sprites(1'b0),.bg_attribute(2'd0),.obj_attribute(8'd0),.obj_x(8'd0),.ppu_read(1'b0),
  .ppu_valid(1'b0),.logical_address(14'd0),.physical_address(22'd0),.scroll_v(15'd0),
  .scroll_t(15'd0),.fine_x(3'd0),.pattern_mode(3'd0),.display_mask(8'h18),
  .palette(192'd0),.scroll_access(1'b0),.query(query),.query_kind(kind),.query_index(address),
  .query_generation(owner),.generation(gen),.response(response),.hit(hit),.data(data),
  .initialized(ready),.owned(owned));
 task tick;@(negedge clk);endtask
 task check_read(input integer index,input bit expected,input bit is_request);
   address=index;query=1;tick();
   if(hit!==expected || response!==is_request || (expected && data!==16'h4000+index))
      $fatal(1,"frame query index=%0d expected=%b hit=%b response=%b data=%h",index,expected,hit,response,data);
   query=0;
 endtask
 initial begin
   repeat(4)tick();reset=0;wait(ready);tick();
   scan=7;dot=257;ce=1;tick();ce=0;scan=8;dot=0;
   if(gen!=1||!frame.joining||owned)$fatal(1,"capture did not start");
   // Inject the evaluated BG events at the planes/collector boundary. Use
   // the real wrapper's generation, query routing and collector copy port.
   force frame.fetch_event=event_on;force frame.fetch_data=event_word;
   force frame.row_commit=commit;force frame.committed_row=rowno;
   force frame.row_patched=1'b0;force frame.blank_no_fetch=1'b0;
   for(int y=0;y<3;y++)begin
     rowno=y;
     for(int x=0;x<33;x++)begin
       event_word=0;event_word[12:0]=y*33+x;event_word[42:41]=1;
       event_word[40:33]=x;event_word[32:25]=y;
       event_on=1;tick();
       if(y==2 && x==0 && frame.compact.different!==1'b1)$fatal(1,"lost scratch prefetch");
     end
     event_on=0;commit=1;tick();commit=0;repeat(35)tick();
     if(y==1)begin
       owner=2;check_read(0,0,0);owner=1;
       kind=4;check_read(0,0,0);kind=0;
       check_read(33,0,1);check_read(32,1,1);check_read(0,1,1);
       // The very next cycle has a new BG fetch on the shared read port.
     end
   end
   check_read(65,1,1);check_read(66,0,1);
   if(frame.compact.group_count!=3||frame.compact.errors)$fatal(1,"collector changed during prefix");
   clear=1;check_read(0,0,0);clear=0;tick();
   if(frame.joining||owned)$fatal(1,"release failed");
   $display("PASS1194 early frame port, generation, kind, newest group, read-to-BG turnaround and release");$finish;
 end
endmodule
