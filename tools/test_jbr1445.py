# SPDX-License-Identifier: MIT
"""Run with the existing licensed Questa wrapper, from repository root."""
from prepare_jbr1445 import OUT
from loader_cart1102 import run

TB="""module checks;
 bit clk,reset,ce,wr,paused,serial;
 bit [15:0] addr;
 bit [7:0] v,bank_byte;
 bit [9:0] idx;
 bit [63:0] restored;
 bit load,store;
 wire [63:0] state_out;
 wire [15:0] mixed;
 wire [7:0] q;
 wire lost;
 cart_top dut(.clk(clk),.reset(reset),.ce(ce),.paused(paused),.prg_write(wr),
    .prg_ain(addr),.prg_din(v),.prg_read(!wr),.prg_dout(q),
    .audio_in(16'hffff),.audio(mixed),.SaveStateBus_Din(restored),.SaveStateBus_Dout(state_out),
    .SaveStateBus_Adr(idx),.SaveStateBus_load(load),.SaveStateBus_wren(load),.restore_bank(store),
    .Savestate_MAPRAMAddr(13'd7),.Savestate_MAPRAMWriteData(bank_byte));
 always #1 serial=~serial;
 nes_dac162 path(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(mixed),.overrun(lost));
 task tick;#5;clk=1;#5;clk=0;endtask
 task cpu;repeat(11)tick();ce=1;tick();ce=0;endtask
 task poke(input int address,input int data);wr=1;addr=address;v=data;cpu();wr=0;endtask
 int t1,t2,low=32767,high=-32768;
 bit [15:0] samples[0:2047];
 initial begin
   reset=1;cpu();reset=0;
   poke('h5015,3);
   poke('h5000,'hbf);poke('h5002,19);poke('h5003,0);
   poke('h5004,'h7e);poke('h5006,39);poke('h5007,0);
   addr='h5015;
   repeat(24000)cpu();
   if(q!==3)$fatal(1,"length");
   repeat(9600)begin
     cpu();
     if($isunknown(mixed) || lost || mixed<32767 || mixed>48127)$fatal(1,"mix");
     t1+=dut.p0!=0;t2+=dut.p1!=0;
     if(path.dac_sample>high)high=path.dac_sample;
     if(path.dac_sample<low)low=path.dac_sample;
   end
   if(t1!=4800 || t2!=2400 || high-low<500)$fatal(1,"pulses %d %d range %d %d",t1,t2,low,high);
   paused=1;idx=36;cpu();restored=state_out;cpu();
   if(restored!==state_out)$fatal(1,"pause");
   idx=32;cpu();bank_byte=state_out[7:0];paused=0;
   for(int i=0;i<2048;i++)begin cpu();samples[i]=mixed;end
   poke('h5015,0);if(q!==0 || mixed!==32767)$fatal(1,"mute");
   reset=1;cpu();reset=0;paused=1;idx=32;store=1;tick();store=0;
   idx=36;load=1;tick();load=0;paused=0;
   for(int i=0;i<2048;i++)begin cpu();if(samples[i]!==mixed)$fatal(1,"restore %d",i);end
   $display("PASS two pulse duty %d %d, DAC %d %d, restore 2048",t1,t2,low,high);$finish;
 end
endmodule
"""
if __name__=='__main__':
    print(run('pulse',OUT/'jbr','checks',TB,'cart_nrom nes_exrom_voyage1073 nes_dac162',OUT=OUT)[-350:])
