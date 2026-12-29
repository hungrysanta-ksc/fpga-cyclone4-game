# SPDX-License-Identifier: MIT
"""Test JBR demand overlap and the last non-consuming divider edge.

Inject a legal 1..7 clock response delay at the ROM port. This is a directed
stress case, not a reconstruction of which request failed on the console.
"""
from pathlib import Path
from loader_cart1102 import run
from prepare_cart1445 import OUT as BASE

OUT = BASE.parent / 'nes-window1446/jbr/timing'


def bench(board, prior):
    core = (board / 'rtl/nes.v').read_text()
    gates = core[core.index('wire wait_eligible='):core.index('assign refresh    = corepause')]
    wait = core[core.index('module nes_sprite_wait1069'):]
    assert 'cart_ppu_ready=rom_ppu_valid,cart_cpu_ready=rom_cpu_valid' in (board/'nes_live_joint.sv').read_text()
    return wait + """
module wait1446;
 localparam bit PRIOR=@PRIOR@;
 reg clk=0,reset=1,active=0,pref=0,reply=0,bad=0;
 always #5 clk=~clk;
 wire cpu_ce=0,cart_ce=0,corepause_active=0,ppu_ce=0,exram_turn=0;
 wire [2:0] div_ppu=3;
 wire [4:0] div_cpu=11;
 wire mr_int=active,prg_allow=active,reset_noSS=reset,ppumem_read=active;
 wire [24:0] prg_linaddr=25'h012342;
 wire [21:0] ppumem_addr=22'h223456;
 wire cart_cpu_ready,cart_ppu_ready,sprite_wait,fault,req;
 wire [21:0] request_addr;
 reg [21:0] inflight;
 wire [7:0] c,p;
 wire [3:0] err;
 @GATES@
 nes_rom_early service(.clk(clk),.reset(reset),
  .cpu_address_valid(1'b0),.ppu_address_valid(1'b0),
  .cpumem_addr(prg_linaddr),.cpumem_read(active),.cpu_sample(active&&!sprite_wait),.cpu_valid(cart_cpu_ready),
  .ppu_prefetch_valid(pref),.ppu_prefetch_address(22'h201000),
  .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(1'b0),
  .cpu_data(c),.ppu_data(p),.ppu_valid(cart_ppu_ready),.rom_ready(!service.busy||reply),.rom_request(req),
  .rom_address(request_addr),.rom_response(reply),.rom_error(1'b0),.rom_response_address(inflight^bad),
  .rom_data(inflight[7:0]),.fault(fault),.error_code(err));
 always @(posedge clk) if(req) inflight<=request_addr;
 integer t,n,d;
 initial begin
  for(d=1;d<=7;d=d+1)begin
   @(negedge clk);reset=0;pref=1;
   @(negedge clk);pref=0;active=1;
   for(t=1;t<=3*d;t=t+1)begin
    reply=t%d==0;#1;
    if(t==3*d && (!PRIOR || t<=16)) begin
     if(sprite_wait || !cart_cpu_ready || !cart_ppu_ready || c!==8'h42 || p!==8'h56)
       $fatal(1,"sample t=%0d",t);
    end else if(t<3*d && (!PRIOR || t<16) && !sprite_wait) $fatal(1,"early");
    @(negedge clk);
   end
   if(PRIOR && 3*d>16 ? !fault || err!=1 : fault) $fatal(1,"fault d=%0d err=%0d",d,err);
   reset=1;reply=0;active=0;
  end
  @(negedge clk);reset=0;active=1;#1;
  for(n=0;sprite_wait && n<40;n=n+1)@(negedge clk);
  if(n!=(PRIOR?15:31))$fatal(1,"bound %0d",n);
  reset=1;active=0;@(negedge clk);
  if(fault || req || sprite_wait || cart_ppu_ready || cart_cpu_ready)$fatal(1,"stop");
  reset=0;active=1;@(negedge clk);reply=1;bad=1;@(negedge clk);
  if(!fault || err!=4)$fatal(1,"wrong tag");
  $display("PASS JBR prior=@PRIOR@ prefetch+CHR+PRG service=1..7 late fault/valid pair, timeout, STOP, wrong address");
  $finish;
 end
endmodule
""".replace('@GATES@', gates).replace('@PRIOR@', str(prior))


def test_delay(board_path):
    OUT.mkdir(parents=True, exist_ok=True)
    for prior, board in ((1, BASE/'jbr/jbr'), (0, Path(board_path))):
        log = run('delay'+str(prior), board, 'wait1446', bench(board, prior),
                  'nes_rom_service', OUT=OUT)
        print(next(line for line in log.splitlines() if '# PASS' in line), flush=True)
