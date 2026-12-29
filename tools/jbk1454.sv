// SPDX-License-Identifier: MIT
// Real CHR store + snapshot + lease. Directed requests on the two boundaries.
module jbk1454;
 bit clk,reset=1,start,collecting,released,geometry,retire,owned;
 bit [15:0] gen=16'hfffc,done,query;
 bit [17:0] addr,read_at;
 bit [7:0] val;
 bit wr,req,active,cancel,blocked;
 wire display,lease,permitted,export_ok,fault,clear;
 wire [15:0] displayed,reply_gen;
 wire [17:0] reply_addr;
 wire [7:0] clean,write_data,data;
 wire [18:0] ram_addr;
 wire valid,invalid,held,grant,ok,conflict,ready,idle,reply,err,we_n;
 reg [7:0] ram[0:524287];
 wire [7:0] ram_q=ram[ram_addr];
 always @(posedge clk)if(!we_n)ram[ram_addr]<=write_data;
 nes_pattern256 mem(.clk(clk),.reset(reset),.clear_mem(1'b0),.boot(21'b0),
    .archive(1'b0),.live(1'b1),.rd(active),.wr(wr),.slot(1'b1),.addr(addr),.value(val),
    .service(1'b0),.restore(1'b0),.offset(18'b0),.payload(8'b0),
    .ram_addr(ram_addr),.we_n(we_n),.ram_q(ram_q),.write_data(write_data),
    .held(held),.stable(valid),.invalid(invalid),.read_addr(read_at),
    .request(req),.grant(grant),.data(data));
 nes_capture_lease201 a(.clk(clk),.reset(reset),.stop(1'b0),.capture_begin(start),
   .frame_owned(owned),.geometry_valid(geometry),.frame_generation(gen),
   .export_release(released),.export_error(4'b0),.source_ready(1'b1),
   .source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd1),
   .reader_drained(idle && !blocked && !req),.retire_commit(retire),.retire_generation(done),
   .release_frame(clear),.lease_valid(lease),.retire_permitted(permitted),
   .export_permitted(export_ok),.captured_generation(displayed),.waiting_display(display),.fault(fault));
 nes_chr_snapshot s(.clk(clk),.reset(reset),.start(start),.changed(1'b0),.collecting(collecting),
    .discard(clear && !geometry),.release_capture(clear),.display_owned(display),.display_gen(displayed),
    .changed_group(addr[12:7]),.clean_pages(clean),.can_start(ok),.conflict(conflict),
    .held(held),.stable(valid),.invalid(invalid),.read_req(req),.cancel(cancel),.grant(grant),
    .scan_data(data),.read_addr(read_at),.read_gen(query),.ready(ready),.idle(idle),
    .response(reply),.error(err),.reply_addr(reply_addr),.reply_gen(reply_gen));
 task tick; #4;clk=1;#4;clk=0;#2;endtask
 task fresh;
   integer n;
   for(n=0;n<100000 && !valid;n=n+1)tick();
   if(!valid || !ok || held || fault)$fatal(1,"no fresh snapshot");
 endtask
 task mutate(input [17:0] location,input [7:0] value);
   addr=location;val=value;wr=1;#1;
   if(valid || ok || !invalid || grant)$fatal(1,"write edge");
   tick();wr=0;repeat(4)tick();
 endtask
 task grab(input [7:0] mask);
   if(!ok || fault)$fatal(1,"capture blocked %h",gen);
   start=1;tick();start=0;gen=gen+1'b1;collecting=1;
   if(ok || !held || clean!==mask || conflict || fault)$fatal(1,"receipt %h expected %h",clean,mask);
 endtask
 task send(input bit good);
   if(!export_ok)$fatal(1,"export overwrites previous lease");
   owned=1;geometry=good;collecting=0;released=1;tick();released=0;owned=0;geometry=0;#1;
   if(good && (!held || !lease || displayed!=gen || fault))$fatal(1,"ownership transfer");
   if(!good && (held || display || fault))$fatal(1,"discard");
 endtask
 task finish;
   if(!permitted)$fatal(1,"early release");
   done=displayed;retire=1;tick();retire=0;
   if(display || fault || (collecting && !held))$fatal(1,"lost ownership");
 endtask
 task get(input [15:0] id,input [7:0] expected);
   read_at=18'h2ec32;query=id;req=1;#1;
   if(!ready || permitted)$fatal(1,"read start");
   tick();
   if(err!==(id!=displayed) || !reply || reply_gen!=id || reply_addr!=read_at ||
      data!==expected || permitted)$fatal(1,"stale CHR read %h %h",data,expected);
   req=0;tick();
 endtask
 initial begin
   for(integer i=0;i<4096;i++)mem.dirty[i]=0;
   tick();reset=0;tick();fresh();
   mutate(18'h2ec32,8'h3a);fresh();grab(0);send(1);
   // A line-7 opportunity before return. The current read can still be in flight.
   blocked=1;tick();if(!ok || permitted)$fatal;
   grab(255);get(displayed,8'h3a);get(gen,8'h3a);
   active=1;req=1;tick();if(ready || reply)$fatal;
   active=0;cancel=1;tick();if(ready || reply)$fatal;
   req=0;cancel=0;blocked=0;tick();
   // Live pattern change during an overlapping capture: throw away only the new capture.
   mutate(18'h2ec32,8'h57);
   if(!conflict || !held || export_ok || ok)$fatal;
   get(displayed,8'h3a);finish();send(0);fresh();grab(0);send(1);get(gen,8'h57);
   // A write after geometry prevents even a clean-looking new generation from starting.
   mutate(18'h2fc31,8'hc9);repeat(100)tick();
   if(ok || valid || conflict || !held)$fatal;
   get(gen,8'h57);finish();fresh();grab(8'h7f);send(1);
   // Retirement and the next capture coincide. Exercise generation rollover.
   repeat(8)begin
     done=displayed;retire=1;grab(8'hff);retire=0;
     if(!held || display || !export_ok)$fatal;
     send(1);get(gen,8'h57);
   end
   grab(255);finish();send(1);get(gen,8'h57);
   // Invalid retire is a fault, never authorization to replace the old image.
   done=displayed-1;retire=1;tick();retire=0;if(!fault || lease || !held)$fatal;
   reset=1;tick();reset=0;tick();fresh();grab(0);send(1);finish();
   for(integer j=0;j<64;j++)begin
     mutate(18'h20000+(j<<7),j);fresh();grab(8'hff^(8'b1<<(j>>3)));send(1);finish();
   end
   grab(255);send(1);grab(255);reset=1;tick();
   if(held || display || ready || fault || ok || clean!==0)$fatal;
   $display("PASS shared CHR, frozen copies, dirty alias 64, concurrent retire, STOP, stale gen, rollover and cold");
   $finish;
 end
endmodule
