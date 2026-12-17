// SPDX-License-Identifier: MIT
// The CPU read oracle and receipts are from Mesen. E0 and E1 are from M4.
`timescale 1ps/1ps
module restart1244_tb;
 bit clk=0,reset=1,active=0,stop=0,ss=1,sck=0,mosi=0,rd=1,wr=1;
 always #5952 clk=~clk;
 bit [23:0] address;
 bit [7:0] din;
 wire [31:0] sampled;
 wire [7:0] menu,dout;
 wire oe,dir,fault,hold,selected,miso,msel,mmiso,menu_write;
 nes_screen_status151 status(.clk(clk),.reset(reset),.active(active),.trace_cancel(stop),
   .address(address),.read_n(rd),.write_n(wr),.romsel_n(1'b1),.data_in(din),
   .bus_drive(dir),.idle_bus_drive(1'b0),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
   .menu_status(menu),.sampled_bus(sampled),.receive_write(menu_write),.selected(msel),.miso(mmiso),
   .pawr_n(1'b1),.port_id(8'd0),.tr_head(1'b0),.tr_section(1'b0),.tr_retired(1'b0),
   .accepted1034(1'b0),.group1034(1'b0),.first905(1'b0),.ret905(1'b0),.evt905(3'd0),
   .writer903(1'b0),.reader903(1'b0),.ready903(1'b0),.snap903(1'b0),.kind903(1'b0),.token903(32'd0));
 nes_sink_bridge165 dut(.clk(clk),.raw_reset(reset),.active(active),.stop(stop),
   .abandon_hold(hold),.address(address),.read_n(rd),.write_n(wr),.romsel_n(1'b1),
   .data_in(din),.data_out(dout),.oe_n(oe),.dir(dir),.menu_status(menu),.sampled_bus(sampled),
   .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_selected(selected),.spi_miso(miso),.fault(fault));
 integer stream,pending,w,r,out,n,k,b,i,j,z,size,count,retired,tiles;
 reg [7:0] tx[0:259],rx[0:259],exp[0:270],saved[0:259];
 task automatic wait_c(input integer c);repeat(c)@(negedge clk);endtask
 task automatic xfer(input integer length);
   integer a,h;
   begin
    ss=0;wait_c(8);
    for(a=0;a<length;a++)for(h=7;h>=0;h--)begin
     mosi=tx[a][h]; wait_c(16);
     rx[a][h]=msel?mmiso:miso;
     sck=1;wait_c(16);sck=0;
    end
    wait_c(8);ss=1;wait_c(12);
   end
 endtask
 task automatic fetch(input [23:0] a,input [7:0] v);
   address=a;rd=0;wait_c(10);
   if(oe!==0 || dir!==1 || dout!==v)$fatal(1,"read %h want %h got %h oe %b packet %d",a,v,dout,oe,count);
   if(a>=24'h400000)$fwrite(stream,"%02x",dout);
   rd=1;wait_c(6);
 endtask
 task automatic put(input [23:0] a,input [7:0] v);
   address=a;din=v;wr=0;wait_c(10);
   if(dir!==0 || (oe!==0 && !menu_write))$fatal(1,"write %h",a);
   wr=1;wait_c(7);
 endtask
 task automatic command;
   if($fscanf(w,"%d",n)!=1)$fatal(1,"short SPI list");
   for(i=0;i<n;i++)if($fscanf(w,"%h",tx[i])!=1)$fatal(1,"short command");
   xfer(n);
   if(fault)$fatal(1,"endpoint fault %d",count);
   if(tx[0]==8'he0)begin
    for(i=0;i<20;i++)$fwrite(out,"%02x",rx[i]);
    $fwrite(out,"\n");$fflush(out);
   end
 endtask
 initial begin
  stream=$fopen("egress.tsv","w");pending=$fopen("busy.txt","w");
  count=0;tiles=0;retired=0;
  w=$fopen("wire.txt","r");r=$fopen("expected.txt","r");out=$fopen("feedback.txt","w");
  wait_c(10);active=1;reset=0;wait_c(20);
  // Put an unretired BEGIN in the previous epoch.
  repeat(4)begin
   if($fscanf(w,"%d",n)!=1)$fatal(1);
   for(i=0;i<n;i++)if($fscanf(w,"%h",tx[i])!=1)$fatal(1);
  end
  command();for(j=0;j<n;j++)saved[j]=tx[j];
  $fclose(w);w=$fopen("wire.txt","r");
  fetch('h6000,1);put('h606b,1);
  if(!hold)$fatal(1,"missing cancel");
  // Early ARM marker cannot release a CPU which never sampled STOP.
  for(j=0;j<20;j++)tx[j]=0;
  tx[0]='he0;tx[18]='ha5;tx[19]='h5a;xfer(20);
  if(!hold || rx[2]!==16)$fatal(1,"early release");
  fetch('h6001,128);
  command();if(!hold || rx[2]!==32)$fatal(1,"unmarked release");
  command();if(hold || rx[2]!==32)$fatal(1,"no release");
  fetch('h6001,0);
  command();if(rx[2]!==48)$fatal(1,"missing fence");
  fetch('h6000,0);fetch('h6001,0);
  command();if(rx[2]!==0)$fatal(1,"not empty");
  for(count=1;count<=112;count++)begin
   command();
   if(count==1)begin
    for(j=0;j<20;j++)tx[j]=0;
    tx[0]='he0;xfer(20);
    for(j=0;j<20;j++)$fwrite(pending,"%02x",rx[j]);
    $fclose(pending);
   end
   if($fscanf(r,"%d",size)!=1)$fatal(1,"short oracle");
   for(j=0;j<size;j++)if($fscanf(r,"%h",exp[j])!=1)$fatal(1,"short data");
   z=16+exp[12];
   fetch('h6000,1);fetch('h6004,z[7:0]);fetch('h6005,z>>8);
   for(j=0;j<z;j++)fetch('h400000+j,exp[j]);
   $fwrite(stream,"\t");
   if(exp[0]==7)begin
    fetch('h6040,1);fetch('h6041,exp[1]);
    for(j=0;j<2;j++)begin
      fetch('h6042+j,exp[14+j]);fetch('h6044+j,exp[10+j]);fetch('h6046+j,exp[8+j]);
    end
    for(j=0;j<4;j++)fetch('h6048+j,exp[16+j]);
    if(size!=32+exp[14])$fatal(1,"tile size");
    for(j=0;j<exp[14];j++)fetch('h400800+j,exp[20+j]);
    for(j=0;j<4;j++)put('h604c+j,exp[16+j]);
    put('h6050,'ha5);tiles+=exp[14];
   end
   $fwrite(stream,"\n");
   for(j=0;j<12;j++)put('h6010+j,exp[size-12+j]);
   put('h601c,'ha5);wait_c(35);
   command();
   if(rx[2]!==2 || rx[6]!==count[7:0])$fatal(1,"bad count");
   if(rx[7]==1)retired++;
  end
  $fclose(stream);
  if(retired!=3)$fatal(1,"missing display ACK");
  // Actual menu request and response registers, no simulated SD loader.
  put('h7002,7);fetch('h6002,'h80);
  tx[0]='h7a;tx[1]=0;tx[2]=0;xfer(3);
  if(rx[1]!==7 || rx[2]!==248)$fatal(1,"exit query");
  tx[1]=7;tx[2]=248;tx[3]=1;tx[4]=254;xfer(5);
  fetch('h6002,1);
  stop=1;wait_c(10);fetch('h6001,128);
  active=0;wait_c(12);
  if(oe!==1 || dir!==0 || menu!==0)$fatal(1,"menu release");
  // A malformed E1 after a clean reset must fail closed.
  active=1;stop=0;wait_c(20);
  for(j=0;j<31;j++)tx[j]=saved[j];tx[30]=~tx[30];xfer(31);
  if(fault!==1)$fatal(1,"bad CRC");
  $display("PASS1244 packets=112 bytes=%0d ack=3 exit=7 crc=1",tiles);
  $finish;
 end
endmodule
