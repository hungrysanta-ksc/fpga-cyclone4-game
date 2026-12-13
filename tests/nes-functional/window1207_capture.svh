// SPDX-License-Identifier: MIT
// Included in the recorded PPU stimulus driver. Release the old source as
// soon as its final data is latched. The window must remain independently valid.
 wire port_available,cell_we,group_we,cart_hit;
 wire [10:0] cell_addr; wire [15:0] raw_cell; wire [4:0] group_addr;
 wire [5:0] column1187;
 reg [23:0] cart_addr;
 reg cart_rd=1,cart_wr=1,cart_stop=0;
 reg [7:0] cart_in;
 wire [7:0] cart_out;
 wire [13:0] query_index=0;
 wire [2:0] query_kind=0;
 wire [15:0] query_generation=0;
 wire query=0;wire response,hit;
 wire release_frame=manual_release;
 nes_native_frame201 #(.TILE_QUERY(0)) frame(.*);
 reg [7:0] pages[0:71*4096-1];
 integer journal,origin,ticks=0,seal_at,done_at,ready_at,release_at,raw_at,fd,f,t,n;
 integer count_map,count_obj;
 string name;
 `include "window1207_bus.svh"
 `ifdef TRANSCRIPT
  `include "window1207_mirror.svh"
 `endif
 always @(posedge clk)begin
   ticks++;
   if(capture_begin)begin
     `ifdef TRANSCRIPT
     if(f==907)epoch=ticks;
     if(f>907 && ticks-epoch!=(f-907)*357368)$fatal(1,"cadence %d",ticks-epoch-(f-907)*357368);
`endif
     origin=ticks;seal_at=-1;done_at=-1;release_at=-1;ready_at=-1;raw_at=-1;
     count_map=0;count_obj=0;
     $fdisplay(journal,"B %0d",f);
   end
   if(frame.cart.fault)$fatal(1,"window fault g=%d t=%d slot=%d gen=%d row=%d",f,ticks-origin,frame.cart.failed,frame.cart.journal.gen,frame.cart.journal.rows_ready);
   if(cell_we || frame.stream_bus[66])raw_at=ticks-origin;
   if(owned && seal_at<0)seal_at=ticks-origin;
   if(manual_release)release_at=ticks-origin;
   if(frame.cart.finished && !capture_begin && done_at<0)done_at=ticks-origin;
   if(frame.cart.map_put)begin
     $fdisplay(journal,"M %0d %0d %0d %0d %0d",ticks-origin,frame.cart.word_at,frame.cart.value,frame.cart.tag,frame.cart.issue);
     count_map++;
   end
   if(frame.cart.obj_put)begin
     $fdisplay(journal,"O %0d %0d %0d %0d %0d %0d",ticks-origin,frame.cart.oam_index,frame.cart.oam,frame.cart.tag,frame.cart.issue,frame.cart.mask);
     count_obj++;
   end
   if(frame.cart.writing && f>906)
     $fdisplay(journal,"W %0d %0d %0d %0d %0d",ticks-origin,frame.cart.journal.actual,frame.cart.journal.record[7:0],frame.cart.journal.independent,frame.cart.journal.expected[7:0]);
   if(!capture_begin && frame.cart.journal.at_end && ready_at<0)ready_at=ticks-origin;
 end
 initial begin
   fd=$fopen("pages.bin","rb");n=$fread(pages,fd);$fclose(fd);
   journal=$fopen("collected.txt","w");
   repeat(4)cycle();reset=0;
   for(f=905;f<=975;f++)begin
     wait(initialized && !frame.cart.busy);cycle();
     `ifdef TRANSCRIPT
     if(f>907)while(ticks+6<epoch+(f-907)*357368)cycle();
     `endif
     name=$sformatf("frame%0d.hex",f);$readmemh(name,stimulus);
     name=$sformatf("frame%0d.palette",f);$readmemh(name,palfile);palette=palfile[0];
     for(t=7*341+256;t<=232*341+1;t++)begin
       cycle();scanline=t/341;dot=t%341;drive=stimulus[t];ppu_ce=1;
       cycle();ppu_ce=0;repeat(2)cycle();
     end
     wait(frame.cart.source_free);cycle();
     if(!geometry_valid || !owned || seal_at<0)$fatal(1,"source");
     manual_release=1;cycle();manual_release=0;
     if(f>906)wait(frame.cart.journal.at_end);
     `ifdef TRANSCRIPT
     if(f>=907)begin
       wait(acks6==f-906 && acks24==f-906);cycle();
       if(other.busy || other.active!=f[0])$fatal(1,"late second phase");
     end else
     `endif
     consume_all(f);
     if(frame.cart.busy || frame.cart.active!=f[0] || count_map!=957 || release_at-seal_at>35102)
       $fatal(1,"retirement %d %d %d %d",f,count_map,release_at,seal_at);
     $fdisplay(journal,"E %0d %0d %0d %0d %0d",raw_at,seal_at,release_at,done_at,ready_at);
     $display("capture1207 %d",f);
   end
   `ifdef TRANSCRIPT
   if(acks6!=69 || acks24!=69)$fatal(1,"missing ACK");
   $display("PASS1207 bus");
   `endif
   $display("PASS1207 capture");$finish;
 end
 initial begin #900000000;$fatal(1,"timeout %d",f);end
endmodule
