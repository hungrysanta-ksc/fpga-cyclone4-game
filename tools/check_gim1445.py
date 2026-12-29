# SPDX-License-Identifier: MIT
"""Run inside the authorized FLOAT job. Synthetic periods, mapper and DAC only."""
from loader_cart1102 import run
from prepare_gim1445 import OUT
tb="""module checks;
 bit clk,reset,ce,wr,paused,sswrite,ssload;
 bit [15:0] addr;
 bit [7:0] data;
 bit [9:0] ssid;
 bit [12:0] lane;
 bit [63:0] wd;
 wire [63:0] rd;
 wire [15:0] mixed;
 wire [24:0] cpu;
 wire [21:0] ppu;
 bit [13:0] pat;
 cart_top dut(.clk(clk),.reset(reset),.ce(ce),.paused(paused),.prg_write(wr),.prg_ain(addr),
  .prg_din(data),.audio_in(16'hffff),.audio(mixed),.prg_aout(cpu),.chr_aout(ppu),
  .chr_ain_orig(pat),.chr_mask(20'h1ffff),
  .SaveStateBus_Din(wd),.SaveStateBus_Adr(ssid),.SaveStateBus_wren(sswrite),
  .SaveStateBus_rst(1'b0),.SaveStateBus_load(ssload),.SaveStateBus_Dout(rd),
  .Savestate_MAPRAMAddr(lane));
 bit serial;
 always #1 serial=~serial;
 wire lost;
 nes_dac162 path(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(mixed),.overrun(lost));
 task tick;#5;clk=1;#5;clk=0;endtask
 task m2;repeat(11)tick();ce=1;tick();ce=0;endtask
 task store(input int n,input int value,input bit mapper=0);
  wr=1;addr=mapper?'h8000:'hc000;data=n;m2();addr=mapper?'ha000:'he000;data=value;m2();wr=0;
 endtask
 logic [63:0] saved[32:39];
 logic [15:0] samples[1536];
 int edges[3];
 bit [2:0] last;
 int high=-32768,low=32767;
 initial begin
  reset=1;m2();reset=0;m2();
  addr='he000;#1;if(cpu!=='h3e000)$fatal(1,"reset vector");
  for(int i=0;i<32;i++)begin
   store(9,i,1);addr='h9fff;#1;if(cpu!==(i*8192+8191))$fatal(1,"PRG %d",i);
  end
  for(int i=0;i<8;i++)begin
   store(i,253-i,1);pat=i*1024;#1;if(ppu!==('h200000+(125-i)*1024))$fatal(1,"CHR %d",i);
  end
  for(int i=0;i<3;i++)begin
    store(2*i,i==0 ? 3 : i==1 ? 4 : 8);
    store(2*i+1,0);store(i+8,15-i);
  end
  store(7,56);
  repeat(137)m2();
  paused=1;
  for(int i=32;i<=39;i++)begin
    ssid=i;tick();
    for(int j=0;j<8;j++)begin
      lane=j;#1;saved[i][j*8+:8]=rd[7:0];tick();
    end
    if($isunknown(saved[i]))$fatal(1,"X in state %d",i);
  end
  ssid=0;paused=0;
  for(int i=0;i<3;i++)last[i]=dut.psg.phase[i][12];
  for(int j=0;j<1536;j++)begin
    m2();samples[j]=mixed;
    if($isunknown(mixed)||mixed<41000||lost)$fatal(1,"tone mix");
    for(int i=0;i<3;i++)begin
      edges[i]+=last[i]^dut.psg.phase[i][12];last[i]=dut.psg.phase[i][12];
    end
    if(path.dac_sample>high)high=path.dac_sample;
    if(path.dac_sample<low)low=path.dac_sample;
  end
  if(edges[0]!=32 || edges[1]!=24 || edges[2]!=12 || high==low)$fatal(1,"count %p",edges);
  reset=1;m2();reset=0;m2();paused=1;ssload=1;
  for(int i=32;i<=39;i++)begin
    ssid=i;wd=saved[i];tick();sswrite=1;tick();sswrite=0;
  end
  ssid=0;ssload=0;paused=0;
  for(int j=0;j<1536;j++)begin
    m2();
    if(mixed!==samples[j] || lost)$fatal(1,"load %d",j);
  end
  store(7,63);repeat(32)m2();
  if(dut.psg.output_level!==281)$fatal(1,"sum %d",dut.psg.output_level);
  $display("PASS 32 PRG pages + CHR mask + 3 5B tones + 1536-cycle restore + DAC span %d %d",low,high);$finish;
 end
endmodule
"""
extra="""
  store(8,16);store(9,0);store(10,0);
  store(11,1);store(12,0);
  for(int shape=0;shape<16;shape++)begin
    store(13,shape);
    for(int k=0;k<98;k++)begin
      int expected;
      bit attack;
      attack=shape[2]^(shape[1] && k[5]);
      expected=attack?(k%32):(31-k%32);
      if(k>=32 && !shape[3])expected=0;
      else if(k>=32 && shape[0])expected=(shape[2]^shape[1])?31:0;
      if(dut.psg.level!==expected)$fatal(1,"shape=%x step=%d expected=%d actual=%d",shape,k,expected,dut.psg.level);
      repeat(16)m2();
    end
  end
  store(6,1);store(7,55);store(8,15);
  repeat(64)m2();
  repeat(256)begin
    logic [16:0] seed;
    seed=dut.psg.lfsr;
    repeat(32)m2();
    if(!seed || dut.psg.lfsr!=={seed[0]^seed[3],seed[16:1]})$fatal(1,"noise feedback");
  end
  $display("PASS 16 envelope shapes and noise feedback");
"""
if __name__=='__main__':
    import sys
    if 'extended' in sys.argv:
        OUT=OUT/'extended'
        tb=tb.replace('$display("PASS 32 PRG',extra+'  $display("PASS 32 PRG')
    print(run('tones',OUT/'gim','checks',tb,'cart_nrom nes_dac162',OUT=OUT)[-460:])
