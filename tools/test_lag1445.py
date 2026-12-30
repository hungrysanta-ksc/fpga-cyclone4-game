# SPDX-License-Identifier: MIT
"""Synthetic operator test: not a song or ROM register stream."""
from loader_cart1102 import run
from prepare_lag1445 import OUT
TEST="""module checks;
 bit clk,reset,mute,wr,save,restore;
 bit [5:0] regno;
 bit [7:0] value,din;
 bit [9:0] addr;
 wire [7:0] q;
 wire [15:0] mixed;
 lag_fm1445 dut(clk,reset,mute,wr,regno,value,save,restore,addr,din,q,16'hffff,mixed);
 task step;#5;clk=1;#5;clk=0;endtask
 task store(input int r,input int v);
  wr=1;regno=r;value=v;step();wr=0;
 endtask
 byte unsigned image[1024];
 bit [15:0] golden[256];
 integer hi,lo,edges;
 initial begin
  reset=1;step();reset=0;
  store(0,1);store(1,1);store(2,63);
  for(int i=0;i<6;i++)begin
    store('h10+i,0);store('h20+i,'h17);store('h30+i,0);
  end
  repeat(864)step();
  save=1;
  for(int i=0;i<1024;i++)begin
   addr=i;step();
   if($isunknown(q))$fatal(1,"uninitialized state %d",i);
   image[i]=q;
  end
  save=0;hi=0;lo=65535;
  for(int i=0;i<256;i++)begin
   repeat(432)step();
   if($isunknown(mixed))$fatal(1,"output");
   if(mixed<lo)lo=mixed;if(mixed>hi)hi=mixed;
   golden[i]=mixed;
  end
  if(hi-lo<15000 || lo<36000 || hi>62000)$fatal(1,"range %d %d",lo,hi);
  for(int i=0;i<6;i++)store('h20+i,0);
  repeat(864)step();
  if(mixed!==49151)$fatal(1,"keyoff");
  save=1;restore=1;
  for(int i=0;i<1024;i++)begin addr=i;din=image[i];step();end
  save=0;restore=0;
  for(int i=0;i<256;i++)begin
   repeat(432)step();if(golden[i]!==mixed)$fatal(1,"restore %d",i);
  end
  mute=1;step();if(mixed!==49151)$fatal(1,"mute");
  mute=0;
  for(int i=0;i<6;i++)store('h30+i,16*(1+i));
  for(int i=0;i<128;i++)begin
   repeat(432)step();if(mixed!=49151)edges++;
  end
  if(edges<64)$fatal(1,"silent presets");
  $display("PASS VRC7a six voices custom+presets key-off and mute, MAPRAM restore 256 samples, range %d..%d",lo,hi);
  $finish;
 end
endmodule
"""
if __name__=='__main__':
    import sys
    use_fm='fm' in sys.argv
    use_env=use_fm or 'envelope' in sys.argv
    if use_env:
        TEST=TEST.replace('store(0,1);store(1,1);store(2,63);', """store(0,33);store(1,33);store(2,63);
  store(4,240);store(5,240);store(6,15);store(7,15);""").replace('repeat(864)step();','repeat(432*72)step();')
    if use_fm:
        TEST=TEST.replace('  $display("PASS', """  // Isolate channel zero and select feedback + carrier half-wave.
  for(int i=0;i<6;i++)store('h30+i,i==0 ? 0 : 15);
  store(3,23);store(2,0);
  edges=0;
  repeat(432*512)begin
    step();
    if(dut.tick==15 && dut.feedback!=0)edges++;
    if(dut.tick==51 && dut.output_wave[7]!==0)$fatal(1,"rectifier");
  end
  if(edges<64)$fatal(1,"no feedback");
  $display("PASS feedback and rectification");
  $display("PASS""")
    target='fm' if use_fm else 'env' if use_env else 'lag'
    from prepare_lag1445 import simulation
    print(run('synth-'+target,simulation() if use_fm else OUT/target,'checks',TEST,'cart_nrom',OUT=OUT)[-450:])
