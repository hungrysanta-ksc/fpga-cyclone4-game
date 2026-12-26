# SPDX-License-Identifier: MIT
"""Bounded latency injection. Do not infer the real incident from this."""
from play_fps1408 import OUT,rom
from loader_cart1102 import run

def late():
    row=None
    for l in (OUT/'third/jump440-pins.txt').read_text().splitlines():
        gap,p,y,x,c=l.split()
        if not 8<int(x,16)<240 or 'x' in p:continue
        v=int(p,16)
        a=(v>>237)&0x3fffff
        if 0x200010<=a<0x240000 and v&(1<<273):
            row=a&~8
            break
    assert row is not None
    data=rom('jump').read_bytes()[16+262144:]
    b=data[row&0x3ffff]
    new=OUT/'band01/bnd'
    old=OUT.parent/'nes-window1357/trial01/bnd'
    assert (new/'nes_rom_service.sv').read_bytes()==(old/'nes_rom_service.sv').read_bytes()
    for base,prior in ((old,1),(new,0)):
        src=(base/'rtl/nes.v').read_text()
        gates=src[src.index('wire wait_eligible='):src.index('wire cpu_window=')]
        wait=src[src.index('module nes_sprite_wait1069'):]
        tb=wait+"""
module late_tb;
 reg clk=0,reset=1,ppu_sample=0,ppumem_read=0,reply=0,wrong=0;
 always #5 clk=~clk;
 wire reset_noSS=reset,corepause_active=0,cpu_ce=0,cart_ce=0;
 reg [2:0] div_ppu=2;
 wire [21:0] ppumem_addr=22'h@ADDR@;
 wire sprite_preview699=0;
 wire [8:0] cycle=40;
 wire valid,hold,fault,req;
 wire [7:0] pixel;
 wire [3:0] err;
 @GATES@
 nes_sprite_wait1069 delay(.clk(clk),.reset(reset),.eligible(wait_eligible),.response_valid(valid),.hold(hold));
 nes_rom_early service(.clk(clk),.reset(reset),.band159(1'b0),.fcg_small(1'b0),
 .chr_plane1(8'd0),.cpu_address_valid(1'b0),.ppu_address_valid(1'b0),
 .cpumem_addr(25'd0),.cpumem_read(1'b0),.cpu_sample(1'b0),
 .ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
 .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(ppu_sample),
 .ppu_data(pixel),.ppu_valid(valid),.rom_ready(1'b1),.rom_request(req),
 .rom_response(reply),.rom_error(1'b0),.rom_response_address(ppumem_addr ^ wrong),
 .rom_data(8'd@BYTE@),.fault(fault),.error_code(err));
 task automatic check(input integer delay_ticks,input bit bad);
  integer i;
  begin
   reset=1;div_ppu=2;ppumem_read=0;ppu_sample=0;reply=0;wrong=bad;
   repeat(3)@(negedge clk);
   reset=0;ppumem_read=1;#1;if(!req)$fatal(1,"request");
   @(negedge clk);
   div_ppu=3;#1;
   for(i=0;i<delay_ticks && hold;i++)@(negedge clk);
   if(i!=(@OLD@ ? 0 : (delay_ticks<15?delay_ticks:15)))$fatal(1,"hold %d",i);
   reply=(i==delay_ticks);#1;
   if(reply && !bad && (!valid || pixel!==8'd@BYTE@ || hold))$fatal(1,"reply");
   @(negedge clk);reply=0;ppu_sample=1;
   @(negedge clk);ppu_sample=0;
   if(bad ? (!fault || err!=4) : i<delay_ticks ? (!fault || err!=2) : fault || pixel!==8'd@BYTE@)$fatal(1,"guard %d %d",err,i);
  end
 endtask
 initial begin
   for(integer n=0;n<=16;n=n+1)check(n,0);
   check(0,1);
   $display("PASS prior=@OLD@ BG row=%h delays=0..16 wrong-address STOP",ppumem_addr);
   $finish;
 end
endmodule
""".replace('@ADDR@',f'{row:x}').replace('@GATES@',gates).replace('@BYTE@',str(b)).replace('@OLD@',str(prior))
        s=run('row'+str(prior),new,'late_tb',tb,'nes_rom_service',OUT=OUT)
        print(next(line for line in s.splitlines() if '# PASS' in line))
if __name__=='__main__':late()
