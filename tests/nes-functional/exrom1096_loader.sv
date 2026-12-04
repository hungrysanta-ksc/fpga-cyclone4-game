`timescale 1ns/1ps
module exrom1096_loader;
 localparam logic [7:0] PROFILE=8'h90;
 wire short_prg;
 reg clk=0,reset=1,ss=1,sck=0,mosi=0;
 always #3 clk=!clk;
 wire miso,ready,loaded,running,failed,spi_failed,start,stop,first,chr,end_load,valid;
 wire [3:0] error;
 wire [21:0] count;
 wire [7:0] data;
 wire check_enable,check_request,check_ready,check_response,check_fault,oe;
 int admitted=0;
 wire [21:0] check_address,check_response_address;
 wire [7:0] check_data;
 tri [15:0] psram_data;
 assign psram_data = !oe ? 16'ha6a6 : 16'hzzzz;
 nes_rom_spi_check endpoint(.mem_clk(clk),.reset(reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
  .spi_miso(miso),.load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .load_begin(first),.load_chr32(chr),.short_prg(short_prg),.load_valid(valid),.load_data(data),.load_end(end_load),
  .start(start),.stop(stop),.fault(spi_failed),.boot_fault(failed),.boot_error(error),
  .check_enable(check_enable),.check_request(check_request),.check_address(check_address),
  .check_ready(check_ready),.check_response(check_response),.check_fault(check_fault),
  .check_response_address(check_response_address),.check_data(check_data));
 nes_rom_boot boot(.clk(clk),.mem_clk(clk),.reset(reset),.read_reset(!running),.load_begin(first),.load_chr32(chr),.short_prg(short_prg),.load_valid(valid),
  .load_data(data),.load_end(end_load),.start(start),.stop(stop),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.boot_fault(failed),.boot_error(error),.loaded_bytes(count),
  .check_enable(check_enable),.check_request(check_request),.check_address(check_address),
  .check_ready(check_ready),.check_response(check_response),.check_fault(check_fault),
  .check_response_address(check_response_address),.check_data(check_data),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 always @(posedge clk)if(check_request)admitted++;
 byte rx[8];
 task automatic packet(input byte cmd,input int addr,input byte arg);
  byte b[8],crc;
  b[0]=cmd;b[1]=addr>>16;b[2]=addr>>8;b[3]=addr;b[4]=arg;b[5]=~arg;crc=0;
  for(int j=0;j<6;j++)begin crc^=b[j];repeat(8)crc=crc[7]?(crc<<1)^8'h07:crc<<1;end
  b[6]=crc;b[7]='ha5;ss=0;#120;
  for(int j=0;j<8;j++)for(int i=7;i>=0;i--)begin
   mosi=b[j][i];#60;sck=1;#60;rx[j][i]=miso;sck=0;
  end
  #120;ss=1;#180;
 endtask
 task automatic status(input byte flags,input int length);
  packet('h65,0,0);
  if(rx[1]!==PROFILE || rx[2]!==flags || {rx[4],rx[5],rx[6]}!==24'(length) ||
     count!==22'(length) || spi_failed || failed)$fatal(1,"state %h/%h count %h",rx[1],rx[2],count);
 endtask
 task automatic readback(input int address);
  packet('h67,address,0);packet('h6a,0,0);
  if(rx[1]!==PROFILE || !rx[2][6] || rx[3]!==8'ha6 || check_fault || spi_failed ||
     {rx[4],rx[5],rx[6]}!==24'(address))
    $fatal(1,"independent check %h %h %h",address,rx[2],rx[3]);
  packet('h68,address,8'ha6);
 endtask
 task automatic restart;
  reset=1;repeat(5)@(negedge clk);reset=0;repeat(5)@(negedge clk);
 endtask
 int prg,n,seen;
 bit inject=0;
 function automatic int pins(input int addr);
  int c;
  c=addr-prg;
  return addr<prg ? addr : 'h200000+(c&~15)+((c&7)<<1)+((c>>3)&1);
 endfunction
 always @(posedge clk)if(check_response && !inject && boot.check_pins!==pins(check_address))
   $fatal(1,"wrong physical read %h %h",check_address,boot.check_pins);
 task automatic edge_write(input int addr);
  @(negedge clk);
  boot.loader.loaded_bytes=addr;
  boot.loader.low_full=(&addr[7:0]);
  packet('h61,addr,'h5a);#1000;
  $display("WRITE %h count %h state %h spi %h boot %h",addr,count,boot.loader.state,endpoint.error_code,error);
  if({boot.loader.load_address[19:0],boot.loader.chip,boot.loader.lane}!==pins(addr) ||
     count!==addr+1 || spi_failed || failed)$fatal(1,"write %h %h %h",addr,count,boot.loader.load_address);
 endtask
 initial begin
  for(int half=0;half<=1;half++)begin
   prg=half?'h80000:'h100000;n=prg+'h100000;
   restart();packet('h60,0,2+4*half);
   edge_write(0);edge_write('h7ffff);edge_write('h80000);
   edge_write('hfffff);edge_write('h100000);edge_write(n-1);
   if(ready || !boot.loader.count_complete)$fatal(1,"length");
   packet('h62,n,0);status(2,n);
   restart();packet('h60,0,3+4*half);packet('h62,n,0);status('h82,n);
   repeat(2)begin
    packet('h63,n,0);status('h86,n);
    packet('h64,n,1);status('h82,n);
   end
   packet('h63,n,0);packet('h64,n,0);status(2,n);
   packet('h63,n,0);if(!spi_failed || running)$fatal(1,"unauthorized restart");
   restart();packet('h60,0,3+4*half);packet('h62,n,0);packet('h66,0,0);
   readback(0);
   for(int addr='h80000;addr<=n;addr+='h80000)begin
    @(negedge clk);endpoint.check_next=addr-1;
    readback(addr-1);
    if(addr<n)readback(addr);
   end
   if(endpoint.check_next!==n)$fatal(1,"final check length");
   seen=admitted;packet('h67,n,0);
   if(!spi_failed || admitted!=seen)$fatal(1,"past end");
   restart();packet('h60,0,3+4*half);packet('h62,n,0);packet('h66,0,0);
   inject=1;force check_response_address=22'h100000;
   packet('h67,0,0);packet('h6a,0,0);
   if(!spi_failed || running)$fatal(1,"wrong bank");
   release check_response_address;inject=0;
   restart();packet('h60,0,2+4*half);packet('h62,0,0);
   if(!(spi_failed || failed) || loaded)$fatal(1,"early END");
   $display("PASS ExROM %h write, readback, bank fault, retained restart, STOP",n);
  end
  $finish;
 end
endmodule
