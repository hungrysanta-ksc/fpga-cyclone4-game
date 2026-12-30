# SPDX-License-Identifier: MIT
"""Standalone experimental audio units and a synthetic through-DAC test."""
from pathlib import Path
from loader_cart1102 import run
from prepare_fps1442 import OUT


def check():
    root=Path(__file__).resolve().parent
    test=(root/'extra_test1442.sv').read_text()
    print(run('extras',root,'checks',test,'sunsoft5b1442 mmc5_audio1442',OUT=OUT)[-270:])
    tb="""module checks;
 bit clk,reset,ce,wr;
 bit [15:0] a;
 bit [7:0] v;
 wire [15:0] mixed;
 psg_tones1442 dut(clk,reset,ce,wr,a,v,16'hffff,mixed);
 task step;#5;clk=1;#5;clk=0;endtask
 task cpu;repeat(11)step();ce=1;step();ce=0;endtask
 task store(input int regno,input int data);
  wr=1;a='hc000;v=regno;cpu();a='he000;v=data;cpu();wr=0;
 endtask
 int edges[3];
 bit [2:0] last;
 initial begin
   reset=1;cpu();reset=0;
   for(int i=0;i<3;i++)begin
     store(2*i,i==0 ? 3 : i==1 ? 4 : 8);
     store(2*i+1,0); store(i+8,15-i);
   end
   store(7,56);
   repeat(128)cpu();
   for(int i=0;i<3;i++)last[i]=dut.phase[i][12];
   repeat(1536)begin
    cpu();
    if($isunknown(mixed) || mixed<41000)$fatal(1,"tone mix");
    for(int i=0;i<3;i++)begin
     edges[i]+=last[i]^dut.phase[i][12];last[i]=dut.phase[i][12];
    end
   end
   if(edges[0]!=32 || edges[1]!=24 || edges[2]!=12)$fatal(1,"count %p",edges);
   store(7,63);repeat(32)cpu();
   if(dut.output_level!==281)$fatal(1,"sum %d",dut.output_level);
   $display("PASS compact 3 channels");$finish;
 end
endmodule
"""
    print(run('tones',root,'checks',tb,'psg_tones1442',OUT=OUT)[-270:])
    tb=(root/'audio_fps1442.sv').read_text()
    tb=tb.replace(' task tick;',"""bit serial;
 always #1 serial=~serial;
 wire lost;
 nes_dac162 path(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(outmix),.overrun(lost));
 int low=32767,high=-32768;
 task tick;""")
    tb=tb[:tb.index('  for(int i=0;i<128;i++)begin\n    idx')]+"""
  repeat(24000)cpu();
  repeat(9000)begin
    cpu();
    if($isunknown(path.dac_sample) || lost)$fatal(1,"audio CDC");
    if(path.dac_sample>high)high=path.dac_sample;
    if(path.dac_sample<low)low=path.dac_sample;
  end
  if(high-low<50 || high-low>4000)$fatal(1,"unexpected range %d %d",low,high);
  $display("PASS DAC range %d %d",low,high);$finish;
 end
endmodule
"""
    for tree in ('n19r','n163'):
        print(run('dac-'+tree,OUT/tree/tree,'checks',tb,'cart_nrom nes_dac162',OUT=OUT)[-270:])


if __name__=='__main__':
    check()
