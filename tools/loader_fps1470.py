# SPDX-License-Identifier: MIT
"""Side-by-side loader checks using real phase durations and impaired commands."""
from play_fps1470 import OUT
from loader_cart1102 import run
import sys

TB = """
module count_tb;
 reg clk=0,rst=0;
 always #3 clk=!clk;
 reg [6:0] action;
 reg [7:0] dat;
 reg [3:0] mode;
 wire [3:0] err[0:1];
 wire [19:0] count[0:1];
 wire [21:0] addr[0:1];
 wire [15:0] bus[0:1];
 wire [12:0] flags[0:1];
 @INSTANCES@
 integer cycles=0;
 always @(negedge clk)if(cycles>1)begin
   if({old.phase,old.count_complete,count[0],err[0],addr[0],bus[0],flags[0]}!==
      {dut.phase,dut.count_complete,count[1],err[1],addr[1],bus[1],flags[1]})
       $fatal(1,"loader mismatch %h %h %h %h",action,count[0],count[1],dut.phase);
   @INVARIANT@
 end
 task step(input [6:0] a);
  action=a;dat=cycles;@(negedge clk);cycles++;
 endtask
 task fresh;
  rst=1;step(0);step(0);rst=0;repeat(4)step(0);
 endtask
 initial begin
  for(int i=0;i<16;i++)begin
    mode=i;fresh();step(1);
    if(!dut.load_ready)$fatal(1,"begin");
    for(int j=0;j<260;j++)begin
     step(4);repeat(130)step(0);
     if(count[1]!=j+1)$fatal(1,"count");
    end
    step(32);step(0);
    fresh();step(3);step(8);step(16);step(0);step(32);
    for(int n=0;n<20;n++)begin
     fresh();step(1);
     #1;old.loaded_bytes=(1<<n)-1;dut.loaded_bytes=old.loaded_bytes;
     @PRESET@
     step(4);repeat(130)step(0);
     if(count[1]!=(1<<n))$fatal(1,"carry %d",n);
    end
  end
  for(int j=0;j<136;j++)begin
    fresh();step(1);step(4);repeat(j)step(0);step(32);repeat(136)step(0);
    for(int k=0;k<128;k++)begin
     fresh();step(1);step(4);repeat(j)step(0);step(k);repeat(2)step(0);
    end
  end
  $display("PASS loader %d",cycles);$finish;
 end
endmodule
"""


def test(key,folder):
    board=OUT/folder/'inputs'
    dst=(board/'nes_rom_loader.sv').read_text()
    src=((OUT/'v47' if key=='v47' else OUT/key/'fit/inputs')/'nes_rom_loader.sv').read_text()
    assert src!=dst
    carrier='reg full1470;' in dst
    room='begin_room1470' in dst
    check=''
    if carrier:check+='if(dut.full1470!==(&count[1][7:0]))$fatal(1,"carry flag");'
    if room:check+="""
    if(dut.begin_room1470!==(dut.phase[0]||dut.phase[4]))$fatal(1,"begin gate");
    if(dut.stop_room1470!==(dut.phase[0]||dut.phase[4]||dut.phase[1]||dut.phase[7]||dut.phase[8]))$fatal(1,"stop gate");
"""
    cfg={'v47':'mode[0]', 'cs1':'mode[0],mode[2:1],mode[3]', 'axd':"(20'h08000 << (mode%5))"}[key]
    inst=''.join(f"""
 {name} {unit}(clk,rst,{cfg},action[0],action[1],action[2],action[3],action[4],action[5],dat,action[6],
 flags[{i}][0],flags[{i}][1],flags[{i}][2],flags[{i}][3],err[{i}],flags[{i}][4],flags[{i}][5],
 count[{i}],addr[{i}],bus[{i}],flags[{i}][6],flags[{i}][7],flags[{i}][8],flags[{i}][9],flags[{i}][10],flags[{i}][11],flags[{i}][12]);
""" for i,(name,unit) in enumerate([('baseline1470','old'),('nes_rom_loader','dut')]))
    tb=src.replace('module nes_rom_loader ','module baseline1470 ')+'\n'+TB.replace('@INSTANCES@',inst).replace('@INVARIANT@',check).replace('@PRESET@','dut.full1470=(&old.loaded_bytes[7:0]);' if carrier else 'old.low_full=(&old.loaded_bytes[7:0]);dut.low_full=old.low_full;' if 'reg low_full;' in dst else '')
    log=run('loader-'+key,board,'count_tb',tb,'nes_rom_loader',OUT=OUT,timeout=400)
    print(next(l for l in log.splitlines() if 'PASS loader' in l),flush=True)


if __name__=='__main__':
    for job in sys.argv[1:]:test(*job.split(':'))
