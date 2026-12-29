// SPDX-License-Identifier: MIT
// Synthetic phase and level tests only.
module checks;
 bit clk,ce,reset,paused,wr;
 bit [15:0] a,apu;
 bit [7:0] v;
 wire [15:0] outmix;
 cart_top dut(.clk(clk),.ce(ce),.reset(reset),.paused(paused),
  .restore_bank(1'b0),.prg_write(wr),.prg_read(1'b0),.prg_ain(a),.prg_din(v),
  .Savestate_MAPRAMWrEn(1'b0),.audio_in(apu),.audio(outmix));
 task tick;#2;clk=1;#2;clk=0;endtask
 task cpu;repeat(11)tick();ce=1;tick();ce=0;endtask
 task write_reg(input int addr,input int val);
   a=addr;v=val;wr=1;cpu();wr=0;
 endtask
 int old_wrap,count,expected,s,idx;
 initial begin
  reset=1;cpu();reset=0;
  write_reg('he000,64);
  write_reg('hf800,128);
  for(int i=0;i<128;i++)begin
    if(i<16)write_reg('h4800,i*17);
    else if(i<96)write_reg('h4800,0);
    else case(i%8)
     4:write_reg('h4800,225); // 32 samples, increment 1
     7:write_reg('h4800,48+((i-95)/8));
     default:write_reg('h4800,0);
    endcase
  end
  apu=65535;write_reg('he000,0);
  for(int i=0;i<128;i++)begin
    idx=4-(i%4);
    s=((1+i/4)%32/2-8)*idx;
    repeat(9)cpu();
    if($signed(dut.dac)!==s)$fatal(1,"phase %d %d %d",i,dut.dac,s);
    paused=1;
    for(int j=0;j<65536;j+=257)begin
      apu=j;tick();
      expected=(j>>1)+(127-s)*96;
      if(outmix!==expected || expected<0 || expected>65535)$fatal(1,"bad mix");
      if(j-s*32>65535 || j-s*32<0)old_wrap++;
      count++;
    end
    paused=0;repeat(6)cpu();
  end
  write_reg('he000,64);tick();
  if(outmix!==(32767+127*96) || old_wrap==0)$fatal(1,"mute");
  $display("PASS N163 active channels 4, levels=%d old overflows=%d new=0",count,old_wrap);
  $finish;
 end
endmodule
