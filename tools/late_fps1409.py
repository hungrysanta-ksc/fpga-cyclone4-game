# SPDX-License-Identifier: MIT
"""Reproduce the debug1408 FK23C first fault on the same sampled CHR address."""
from board_fps1409 import BASE,OUT,TREES
from play_fps1408 import rom
from loader_cart1102 import run

# Only trace fields, no part of the game or save.
CONTEXT=0xe20141c01a20e00d
PPU=0x3e94080000343434

def test_delay():
    addr=CONTEXT & 0x1ffffff
    assert addr==((CONTEXT>>25)&0x3fffff) and ((CONTEXT>>47)&255)==2
    line,dot=PPU>>55,(PPU>>46)&511
    assert (line,dot)==(125,80)
    data=rom('chaos').read_bytes()[16+524288:]
    value=data[addr-0x200000]
    from images_fps1409 import trial
    for prior,board in [(1,BASE/TREES['fk']/'fk'),(0,trial('fk')/'fk')]:
        core=(board/'rtl/nes.v').read_text()
        joint=(board/'nes_live_joint.sv').read_text()
        ready=next(line for line in joint.splitlines() if 'assign rom_ppu_valid=' in line)
        gates=core[core.index("wire wait_eligible="):core.index("assign refresh    = corepause")]
        wait=core[core.index("module nes_sprite_wait1069"):]
        code=wait+"""
module late_tb;
 reg clk=0,reset=1,ppumem_read=0,reply=0,wrong=0;
 always #5 clk=~clk;
 wire reset_noSS=reset,corepause_active=0,cpu_ce=0,cart_ce=0;
 reg [2:0] div_ppu=1;
 wire [4:0] div_cpu=7;
 wire ppu_ce=div_ppu==4,mr_int=0,prg_allow=0;
 wire [15:0] prg_addr=0;
 reg [21:0] ppumem_addr=22'h@ADDR@;
 wire sprite_preview699=0;
 wire [8:0] cycle=@DOT@;
 wire ppu_from_rom,rom_ppu_valid;
 wire memory_ready=!reset;
 @READY@
 wire cart_ppu_ready=rom_ppu_valid;
 wire cart_cpu_ready,sprite_wait,fault,req,trig;
 wire [7:0] pixel;
 wire [3:0] err;
 wire [63:0] context_value;
 @GATES@
 nes_rom_early service(.clk(clk),.reset(reset),
 .cpu_address_valid(1'b0),.ppu_address_valid(1'b0),
 .cpumem_addr(25'd0),.cpumem_read(1'b0),.cpu_sample(1'b0),.cpu_valid(cart_cpu_ready),
 .ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
 .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(ppu_ce),
 .ppu_data(pixel),.ppu_valid(ppu_from_rom),.rom_ready(!service.busy),.rom_request(req),
 .rom_response(reply),.rom_error(1'b0),.rom_response_address(ppumem_addr ^ wrong),
 .rom_data(8'd@BYTE@),.fault(fault),.error_code(err),.fault_context(context_value),.fault_trigger(trig));
 task automatic check(input integer delay_ticks,input bit bad);
  integer i;
  begin
   reset=1;div_ppu=1;ppumem_read=0;reply=0;wrong=bad;
   repeat(3)@(negedge clk);
   reset=0;ppumem_read=1;#1;if(!req)$fatal(1,"no demand");
   @(negedge clk);div_ppu=2;
   @(negedge clk);div_ppu=3;#1;
   for(i=0;i<delay_ticks && sprite_wait;i++)@(negedge clk);
   if(i!=(@OLD@ ? 0 : (delay_ticks<15?delay_ticks:15)))$fatal(1,"hold %d",i);
   reply=(delay_ticks==i);#1;
   if(reply && !bad && (!cart_ppu_ready || pixel!==8'd@BYTE@ || sprite_wait))$fatal(1,"reply");
   @(negedge clk);reply=0;div_ppu=4;#1;
   if(@OLD@ && !bad && delay_ticks>0 && (!trig || context_value!==64'h@CTX@))$fatal(1,"context %h",context_value);
   @(negedge clk);div_ppu=1;
   if(bad ? (!fault || err!=4) : i<delay_ticks ? (!fault || err!=2) : fault || pixel!==8'd@BYTE@)$fatal(1,"guard %d %d",err,i);
   reset=1;ppumem_read=0;@(negedge clk);
   if(fault || req || sprite_wait || cart_ppu_ready)$fatal(1,"stop");
  end
 endtask
 initial begin
   for(integer n=0;n<=16;n=n+1)check(n,0);
   check(0,1);
   ppumem_addr=22'h201fff;div_ppu=3;reset=0;ppumem_read=1;#1;
   if(req || sprite_wait)$fatal(1,"RAM read stalled");
   $display("PASS FK prior=@OLD@ trace=@CTX@ ROM=0..16 RAM bypass, wrong-address and STOP");
   $finish;
 end
endmodule
"""
        for key,val in dict(ADDR=f'{addr:x}',DOT=dot,BYTE=value,GATES=gates,READY=ready,OLD=prior,CTX=f'{CONTEXT:x}').items():
            code=code.replace('@'+key+'@',str(val))
        s=run('delay'+str(prior),board,'late_tb',code,'nes_rom_service',OUT=OUT)
        print(next(l for l in s.splitlines() if '# PASS' in l))
