# SPDX-License-Identifier: MIT
"""Synthetic 1445/1446 DAC comparison, normal menu and paused state restore."""
import json
import re
from loader_cart1102 import run
from prepare_lag1446 import OUT,BASE
from mapper_lag1445 import TB as BANKS
from test_lag1445 import TEST

LEVEL=r"""module level;
 bit clk,serial,reset,paused,mute,wr,save,restore;
 bit [5:0] regno;
 bit [7:0] value,din;
 bit [9:0] addr;
 wire [7:0] q;
 bit [15:0] apu;
 wire [15:0] a,b;
 wire lost1,lost2;
 lag_fm1445 dut(clk,reset,mute,paused,wr,regno,value,save,restore,addr,din,q,apu,b);
 old_fm old(clk,reset,mute,wr,regno,value,save,restore,addr,din,,apu,a);
 nes_dac162 out(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(b),.overrun(lost2));
 old_dac refdac(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(a),.overrun(lost1));
 always #1 serial=~serial;
 task step;#4;clk=1;#4;clk=0;endtask
 task store(input int r,input int v);
  wr=1;regno=r;value=v;step();wr=0;
 endtask
 integer lo,hi,lo2,hi2,x,y;
 task span(input int part);
  lo=32767;hi=-32768;lo2=32767;hi2=-32768;
  repeat(128)begin
   if(part==3)apu=apu^16'h4000;
   repeat(512)step();
   x=$signed(refdac.dac_sample);y=$signed(out.dac_sample);
   if($isunknown({refdac.dac_sample,out.dac_sample})||lost1||lost2)$fatal(1,"DAC");
   if(x<lo)lo=x;if(x>hi)hi=x;
   if(y<lo2)lo2=y;if(y>hi2)hi2=y;
  end
  $display("span %d previous %d current %d",part,hi-lo,hi2-lo2);
 endtask
 byte unsigned image[128];
 int divider;
 initial begin
  apu='hffff;reset=1;repeat(6)step();reset=0;
  // Constant-volume synthetic carrier. Code 8 is the modal nonzero
  // level written by the test cartridge. No ROM audio replay.
  store(0,33);store(1,33);store(2,63);
  store(4,240);store(5,240);store(6,15);store(7,15);
  store('h10,0);store('h20,'h17);store('h30,8);
  repeat(512*2304)step();
  span(0);
  if(hi-lo<50 || hi2-lo2<12*(hi-lo))$fatal(1,"insufficient FM gain");
  repeat(53)step();paused=1;
  repeat(432)step();
  if(dut.tick!==0 || b!==32767)$fatal(1,"not stopped");
  divider=dut.count;
  for(int i=0;i<128;i++) image[i]=dut.mem[i];
  repeat(512*1280)step();
  span(1);
  if((hi-lo)<50 || (hi2-lo2)>4 || lo2< -4 || hi2>4)$fatal(1,"lingering note");
  if(divider!==dut.count || dut.tick!==0)$fatal(1,"envelope tick advanced");
  for(int i=0;i<128;i++)if(dut.mem[i]!==image[i])$fatal(1,"operator drift");
  paused=0;
  repeat(432*12)step();span(2);
  if(hi2-lo2<1500)$fatal(1,"no resume");
  mute=1;span(3);
  if(hi2-lo2<7900 || hi2-lo2>9200)$fatal(1,"APU gain");
  $display("PASS FM 1445/1446 DAC, menu pause/resume and APU");
  $finish;
 end
endmodule
"""
def check():
    board=OUT/'lag'
    assert ".paused            (corepause_active)" in (board/'rtl/nes.v').read_text()
    old=(BASE/'cart_nrom.sv').read_text().split('module lag_fm1445(')[1]
    header="wire [7:0] output_wave=(half_wave && wave[7]) ? 8'd0 : wave;"
    old=old.replace(header,'').replace('reg [7:0] wave;','reg [7:0] wave;\n'+header)
    body='module old_fm('+old+'\n'+(BASE/'nes_dac162.sv').read_text().replace('module nes_dac162(', 'module old_dac(')
    log=run('level',board,'level',body+'\n'+LEVEL,'cart_nrom nes_dac162',OUT=OUT)
    print(log[-580:],flush=True)
    spans=re.findall(r'span\s+(\d+) previous\s+(\d+) current\s+(\d+)',log)
    assert len(spans)==4
    t=TEST.replace('clk,reset,mute,wr,regno',"clk,reset,mute,1'b0,wr,regno").replace(
        'store(0,1);store(1,1);store(2,63);','store(0,33);store(1,33);store(2,63);store(4,240);store(5,240);store(6,15);store(7,15);').replace(
        'repeat(864)step();','repeat(432*72)step();').replace('49151','32767').replace('lo<36000 || hi>62000','lo<20000 || hi>45000')
    print(run('synth',board,'checks',t,'cart_nrom',OUT=OUT)[-430:],flush=True)
    print(run('mapper',board,'checks',BANKS.replace('cart_top dut(', "cart_top dut(.paused(1'b0),"),'cart_nrom',OUT=OUT)[-360:],flush=True)
    result={label:{'1445':int(a),'1446':int(b)} for label,(_,a,b) in zip(('volume8','paused','resume','apu'),spans)}
    (OUT/'gain.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':check()
