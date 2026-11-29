module mixed_snapshot1067_tb #(parameter MAPPER=191);
 localparam WIDTH=MAPPER==191 ? 11 : 12;
 localparam BASE=MAPPER==191 ? 'h20000 : 'h2000;
 reg clk=0,reset=1,change=0,start=0,collect=0,discard=0,retire=0,req=0,cancel=0;
 reg [15:0] gen=1,retgen=0,readgen=1;
 reg [17:0] addr=BASE;
 reg [7:0] scan_q=0,live[0:(1<<WIDTH)-1];
 wire can,conflict,ready,response,error,same;
 wire [12:0] scan;
 wire [7:0] q;
 wire [17:0] reply_addr;
 wire [15:0] reply_gen;
 always @(posedge clk)scan_q<=live[scan[WIDTH-1:0]];
 nes_mixed_snapshot1067 #(.WIDTH(WIDTH),.BASE(BASE)) dut(
  .clk(clk),.reset(reset),.changed(change),.start(start),.collecting(collect),
  .discard(discard),.retire(retire),.start_gen(gen),.retire_gen(retgen),
  .can_start(can),.conflict(conflict),.scan_addr(scan),.scan_data(scan_q),
  .read_req(req),.cancel(cancel),.read_addr(addr),.read_gen(readgen),
  .ready(ready),.response(response),.error(error),.data(q),.reply_addr(reply_addr),
  .reply_gen(reply_gen),.frame_unchanged(same));
 int cycles=0;
 task tick; #2;clk=1;#2;clk=0;#1;if(++cycles>100000)$fatal;endtask
 task capture;while(!can)tick();start=1;tick();start=0;endtask
 task get(input int a,g,expected,input bit bad);
   addr=a;readgen=g;req=1;#1;if(!ready)$fatal;tick();req=0;
   `ifdef TEST_SHARED_OWNER
   if(!response || error!==bad || (!bad && (reply_addr!==addr || reply_gen!==readgen || q!==expected)))
`else
   if(!response || error!==bad || reply_addr!==addr || reply_gen!==readgen || (!bad && q!==expected))
`endif
   $fatal(1,"read %h %d %h",addr,g,q);
   tick();
 endtask
 initial begin
   for(int i=0;i<(1<<WIDTH);i++)live[i]=(i*13)^8'hb7;
   tick();reset=0;repeat(111)tick();
   live[0]=8'h53;change=1;tick();change=0;
   capture();if(same)$fatal;
   for(int i=0;i<(1<<WIDTH);i++)get(BASE+i,1,live[i],0);
   collect=1;live[0]=8'h91;change=1;tick();change=0;collect=0;
   if(!conflict)$fatal;
   get(BASE,1,'h53,0);get(BASE,2,0,1);get(BASE+(1<<WIDTH),1,0,1);
   retire=1;retgen=0;tick();retire=0;get(BASE,1,'h53,0);
   retire=1;retgen=1;tick();retire=0;gen=2;capture();
   if(same || conflict)$fatal;
   get(BASE,2,'h91,0);
   retire=1;retgen=2;tick();retire=0;gen=3;capture();if(!same)$fatal;
   discard=1;tick();discard=0;gen=4;capture();if(same)$fatal;
   cancel=1;req=1;tick();if(ready || response)$fatal;
   reset=1;tick();reset=0;cancel=0;req=0;gen=1;capture();
   get(BASE,1,'h91,0);$display("PASS M9K snapshot mapper=%0d bytes=%0d",MAPPER,1<<WIDTH);$finish;
 end
endmodule
