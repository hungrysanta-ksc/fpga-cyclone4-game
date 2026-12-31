# SPDX-License-Identifier: MIT
"""Compare boot status, verified read addresses and malformed transfers on EX5."""
from play_fps1470 import OUT
from loader_cart1102 import run


def test():
    base=(OUT/'fit-epoch/inputs/nes_rom_spi.sv').read_text()
    tb=base.replace('module nes_rom_spi_check(', 'module baseline1470(')+"""
module boot1470;
 bit clk,rst,ss,sck,mosi,reply;
 bit [20:0] tag;
 wire [22:0] a,b;
 wire [20:0] aa,bb;
 baseline1470 orig(clk,rst,ss,sck,mosi,a[22],a[21],1'b1,1'b1,1'b0,1'b0,4'd0,21'h140000,
   a[20],a[19],a[18],a[17],a[16],a[15],a[14:7],a[6],a[5:2],a[1],a[0],aa,1'b1,reply,1'b0,tag,8'h2d);
 nes_rom_spi_check dut(clk,rst,ss,sck,mosi,b[22],b[21],1'b1,1'b1,1'b0,1'b0,4'd0,21'h140000,
   b[20],b[19],b[18],b[17],b[16],b[15],b[14:7],b[6],b[5:2],b[1],b[0],bb,1'b1,reply,1'b0,tag,8'h2d);
 integer cycles=0,reads=0;
 task tick;
  #2;clk=1;#2;clk=0;#1;
  if(a!==b || orig.offset!==dut.offset || orig.check_next!==dut.check_next)$fatal(1,"mismatch %d",cycles);
  if(dut.byte_count>=1 && dut.byte_count<=7 && orig.snapshot!==dut.snapshot)$fatal(1,"response");
  if(a[0])begin
   if(aa!==bb || aa!==tag)$fatal(1,"address");
   reads++;
  end
  cycles++;
 endtask
 task clear_spi;
  ss=1;sck=0;rst=1;tick();rst=0;repeat(10)tick();
 endtask
 task send(input [7:0] cmd,input [23:0] address,input [7:0] arg,input integer n);
  reg [63:0] data; reg [7:0] crc;
  data={cmd,address,arg,~arg,8'd0,8'ha5};crc=0;
  for(integer j=7;j>=2;j--)crc=orig.crc_byte(crc,data[8*j+:8]);
  data[15:8]=crc;
  ss=0;repeat(5)tick();
  for(integer j=0;j<n;j++)begin
   mosi=data[63-(j%64)];repeat(3)tick();sck=1;repeat(4)tick();sck=0;repeat(4)tick();
  end
  ss=1;repeat(15)tick();
 endtask
 initial begin
  for(integer i=0;i<256;i++)begin
   clear_spi();send(i,$urandom,$urandom,64);
   clear_spi();send(8'h6a,$urandom,$urandom,i%81);
  end
  for(integer i=0;i<9;i++)begin
   clear_spi();send(8'h66,0,0,64);
   case(i)
    0:tag=0;1:tag=1;2:tag=255;3:tag=256;4:tag=65535;5:tag=65536;
    6:tag=21'hfffff;7:tag=21'h100000;8:tag=21'h13ffff;
   endcase
   orig.check_next=tag;dut.check_next=tag;repeat(8)tick();
   send(8'h67,tag,0,64);
   if(reads!=i+1 || b[6])$fatal(1,"read %d %h",i,b);
   reply=1;tick();reply=0;repeat(10)tick();
   send(8'h6a,0,0,64);send(8'h68,tag,8'h2d,64);
   if(b[6] || dut.check_next!==tag+1)$fatal(1,"ack %d %h",i,b);
  end
  $display("PASS boot %d %d",cycles,reads);$finish;
 end
endmodule
"""
    res=run('boot-ex5',OUT/'fit-boot/inputs','boot1470',tb,'nes_rom_spi',OUT=OUT,timeout=300)
    print(next(l for l in res.splitlines() if 'PASS boot' in l),flush=True)
