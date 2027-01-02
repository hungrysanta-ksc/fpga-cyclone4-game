# SPDX-License-Identifier: MIT
"""Exercise EX5 serial wrap protection and VRC6 boot SPI ownership."""
from play_fps1470 import OUT
from loader_cart1102 import run


def epoch():
    base=(OUT/'ex5/fit/inputs/nes_source_epoch207.sv').read_text()
    tb=base.replace('module nes_source_epoch207(', 'module reference1470(')+"""
module epoch_test;
 bit clk,nclk,rst,local_rst,issue,valid,loaded,running,fault;
 always #3 clk=!clk;
 always #11 nclk=!nclk;
 wire [34:0] a,b;
 reference1470 orig(clk,nclk,rst,local_rst,issue,valid,loaded,running,fault,21'h140000,a[34],a[33],a[32],a[31:0]);
 nes_source_epoch207 dut(clk,nclk,rst,local_rst,issue,valid,loaded,running,fault,21'h140000,b[34],b[33],b[32],b[31:0]);
 integer samples=0;
 task step(input bit begin_load);
    issue=begin_load;
    @(negedge clk);
    if({a,orig.gray,orig.serial,orig.exhausted}!=={b,dut.gray,dut.serial,dut.exhausted})$fatal(1,"serial mismatch");
    if(dut.low_full1470!==(&dut.serial[15:0])||dut.high_full1470!==(&dut.serial[31:16]))$fatal(1,"carry");
    samples++;
 endtask
 initial begin
   rst=1;local_rst=1;step(0);rst=0;local_rst=0;loaded=1;running=1;
   repeat(131080)step(1);
   repeat(50)step(0);
   if(!b[34])$fatal(1,"not released");
   repeat(16000)begin
     {local_rst,valid,loaded,running,fault}=$urandom;
     step($urandom_range(1));
   end
   local_rst=0;valid=0;loaded=1;running=1;fault=0;
   orig.serial=32'hfffefffb;dut.serial=orig.serial;dut.low_full1470=0;dut.high_full1470=0;
   repeat(65545)step(1);
   repeat(48)step(0);
   if(dut.serial!==32'hffffffff || !dut.exhausted || b[34])$fatal(1,"rollover");
   rst=1;local_rst=1;step(0);rst=0;local_rst=0;repeat(48)step(0);
   if(!b[34])$fatal(1,"restart");
   $display("PASS epoch %d",samples);$finish;
 end
endmodule
"""
    res=run('epoch-ex5',OUT/'fit-epoch/inputs','epoch_test',tb,'nes_source_epoch207 nes_domain_reset124',OUT=OUT)
    print(next(l for l in res.splitlines() if 'PASS epoch' in l),flush=True)


def select():
    tb="""
module select_test;
 bit clk,rst,ss,sck,mosi;
 wire selected;
 integer count=0,hit=0;
 nes_rom_spi_check dut(.mem_clk(clk),.reset(rst),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_selected(selected));
 task tick;
  #2;clk=1;#2;clk=0;#1;
  if(selected!==(!rst && !ss && dut.ours))$fatal(1,"select");
  count++;if(selected)hit++;
 endtask
 initial begin
  for(int i=0;i<256;i++)begin
    rst=1;ss=1;tick();rst=0;repeat(9)tick();ss=0;repeat(9)tick();
    for(int j=7;j>=0;j--)begin
      mosi=i[j];repeat(6)tick();sck=1;repeat(6)tick();sck=0;
    end
    if(selected!==(i[7:4]==6))$fatal(1,"decode");
    rst=1;#1;if(selected!==0)$fatal(1,"async cancel");
    tick();ss=1;tick();
  end
  if(hit<16)$fatal(1,"selection coverage");
  $display("PASS select %d %d",count,hit);$finish;
 end
endmodule
"""
    res=run('select-vrc6',OUT/'fit-select2/inputs','select_test',tb,'nes_rom_spi',OUT=OUT)
    print(next(l for l in res.splitlines() if 'PASS select' in l),flush=True)
