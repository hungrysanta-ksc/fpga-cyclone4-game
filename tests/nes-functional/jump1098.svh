// Pin model for the cartridge async RAM, shared by PPU, state port and tile producer.
 bit first,writing,begin_frame,seal_frame,drop,retire,request,cancel,rendering;
 bit touched[0:32767];
 logic [21:0] wraddr;
 logic [14:0] offset;
 logic [7:0] value;
 logic [17:0] query;
 logic [15:0] tag=7,retired=7;
 wire [18:0] ram_addr;
 wire [7:0] bus_data,reply_data;
 wire [15:0] response_gen;
 wire [17:0] response_addr;
 wire oe_n,we_n,drive,cleared,ready,resp,err,can_start,blocked,conflict,unchanged;
 wire [7:0] ram_q=oe_n ? 8'hzz : rom[ram_addr[14:0]];
 nes_chr_jump1098 mem(.clk(clk),.reset(reset),.paused(paused),.first(first),
   .live_address(writing?offset:physical[14:0]),.rendering(rendering),.live_read(fetch),
   .live_write(writing && !paused),.live_data(value),.state_address({10'h40,offset}),
   .state_write(writing && paused),.state_data(value),.start(begin_frame),.finish(seal_frame),
   .discard(drop),.retire(retire),.generation(16'd7),.retire_gen(retired),
   .req(request),.cancel(cancel),.addr(query),.gen(tag),.ready(ready),.idle(),
   .response(resp),.error(err),.data(reply_data),.reply_addr(response_addr),.reply_gen(response_gen),
   .can_start(can_start),.blocked(blocked),.conflict(conflict),.cleared(cleared),.unchanged(unchanged),
   .ram_addr(ram_addr),.oe_n(oe_n),.we_n(we_n),.drive(drive),.out_data(bus_data),.ram_q(ram_q));
 always @(posedge clk)if(!reset)begin
   if(drive && !oe_n)$fatal(1,"bus conflict");
   if(!we_n)begin
     if(!drive || ram_addr[18:15]!==15)$fatal(1,"write");
     rom[ram_addr[14:0]]<=bus_data;
   end
 end
 task pattern_write(input bit state_mode,input int addr,d);
   paused=state_mode;first=1;writing=1;offset=addr;value=d;tick();
   writing=0;first=0;repeat(3)tick();
   #1;if(paused && ram_q!==d[7:0])$fatal(1,"restore byte %h",addr);
   paused=0;
 endtask
 task test_pattern;
   tall=0;sprite=0;write_reg('h5101,3);write_reg('h5104,0);
   for(int j=0;j<32;j++)begin
     write_reg('h5120,j);ppu='h3ff;#1;
     if(physical!==('h2003ff+j*1024))$fatal(1,"bank %d address %h",j,physical);
     pattern_write(0,physical[14:0],j);
   end
   for(int j=31;j>=0;j--)begin
     write_reg('h5120,j);#1;if(ram_q!==j)$fatal(1,"alias %d",j);
   end
   for(int j=0;j<32768;j++)pattern_write(1,j,j^(j>>8)^'ha5);
   begin_frame=1;tick();begin_frame=0;seal_frame=1;tick();seal_frame=0;
   first=1;request=1;fetch=1;#1;if(ready)$fatal;fetch=0;
   for(int j=0;j<32768;j++)begin
     query=j;first=1;#1;if(!ready)$fatal;
     tick();first=0;repeat(2)tick();
     if(!resp || err || response_addr!==j || response_gen!==7 || reply_data!==((j^(j>>8)^'ha5)&255))$fatal(1,"tile %h",j);
     tick();
   end
   first=1;query='h8000;tick();if(!err || !resp)$fatal;
   tick();query=0;tag=8;tick();if(!err || !resp)$fatal;
   tick();tag=7;tick();cancel=1;tick();cancel=0;request=0;tick();if(resp)$fatal;
   writing=1;retired=6;retire=1;tick();if(!blocked)$fatal;
   retired=7;tick();if(blocked)$fatal;writing=0;retire=0;
   begin_frame=1;rendering=1;tick();begin_frame=0;
   pattern_write(0,1,4);if(!conflict)$fatal;
   drop=1;tick();drop=0;if(!can_start)$fatal;
   pattern_write(1,100,253);reset=1;tick();reset=0;
   repeat(131072)tick();
   for(int j=0;j<32768;j++)if(rom[j]!==0)$fatal;
   $display("PASS state/tile 32768 bytes, stale generation, bounds, discard, STOP and cold clear");
 endtask
