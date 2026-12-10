module shadow1160;
 bit clk,reset=1,clear_mem=0,live,rd,wr,service,restore,request,cancel,start,discard,retire,collecting;
 always #5 clk=!clk;
 bit [19:0] boot;
 bit [17:0] addr,offset,read_addr;
 bit [7:0] value,payload;
 bit [15:0] read_gen=7,retire_gen=7;
 wire fine_receipt,frame_unchanged,idle; wire [7:0] clean_pages;
 wire held,invalid,stable,grant,can_start,conflict,ready,response,error;
 wire [18:0] ram_addr;
 wire [17:0] scan_addr,reply_addr;
 wire [15:0] reply_gen;
 wire [7:0] q,data,write_data,scan_data;
 wire oe_n,we_n,drive_data;
 reg [7:0] ram[0:524287];
 reg [7:0] gold[0:262143];
 bit [1:0] counter;
 always @(posedge clk)counter<=counter+1'b1;
 wire slot=counter==0;
 wire [7:0] ram_q=oe_n?8'hzz:ram[ram_addr];
 always @(negedge clk)if(!reset)begin
   if(!we_n)begin
     if(!oe_n || !drive_data || (ram_addr[18] && held))$fatal(1,"SRAM owner");
     ram[ram_addr]=write_data;
   end

 end
 always @(posedge clk)if(!reset && dut.new_write && dut.phase!=0)$fatal(1,"lost write");
 nes_pattern256 dut(.read_addr(scan_addr),.data(scan_data),.*);
 nes_chr_snapshot view(.changed(1'b0),.changed_group(6'd0),.start_gen(16'd7),.read_req(request),.*);
 task automatic tick;@(negedge clk);endtask
 task automatic store(input int x,v);
  while(!slot)tick();
  live=1;addr=x;wr=1;value=v;gold[x]=v;
  repeat(4)tick();wr=0;live=0;repeat(4)tick();
 endtask
 task automatic fetch(input int x,v);
  read_addr=x;request=1;#1;
  while(!ready)begin tick();#1;end
  tick();request=0;
  if(!response || reply_addr!==x || reply_gen!=read_gen || error!=(read_gen!=7) || data!==v[7:0])$fatal(1,"snapshot %h got %h expected %h",x,data,v);
  tick();
 endtask
 task automatic acquire;
  while(!can_start)tick();
  for(int i=0;i<262144;i++)if(ram[i]!==gold[i] || ram[262144+i]!==gold[i])$fatal(1,"dirty %h %h %h %h",i,ram[i],ram[262144+i],gold[i]);
  start=1;tick();start=0;
  if(!held)$fatal;
 endtask
 initial begin
  repeat(4)tick();reset=0;clear_mem=1;
  for(int i=0;i<1048576;i++)begin boot=i;gold[i>>2]=0;tick();end
  clear_mem=0;
  for(int i=0;i<256;i++)store(1024*i+15,i^'h9b);
  acquire();collecting=1;
  for(int i=0;i<256;i++)fetch(1024*i+15,i^'h9b);
  store(262143,'haa);
  if(!conflict)$fatal(1,"missed conflict");
  discard=1;tick();discard=0;collecting=0;
  acquire();store(262143,'h7d);fetch(262143,'haa);
  read_gen=9;fetch(262143,'haa);read_gen=7;
  retire=1;retire_gen=9;tick();if(!held)$fatal;
  retire_gen=7;tick();retire=0;
  for(int i=0;i<1200;i++)store((i*12347)%262144,i);
  acquire();fetch(262143,'h7d);
  cancel=1;request=1;tick();if(response || ready)$fatal;
  reset=1;tick();if(held || drive_data || !we_n)$fatal;
  $display("PASS 256 pages, writes during copy, conflict, frozen read, stale generation, cancel and STOP");$finish;
 end
 initial begin repeat(7000000)tick();$fatal(1,"timeout %h",dut.cursor);end
endmodule
