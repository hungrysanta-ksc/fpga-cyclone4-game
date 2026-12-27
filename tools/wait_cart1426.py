# SPDX-License-Identifier: MIT
"""Exercise the actual M36 ROM arbiter and the divider's final wait gate.

Response timing is injected at the memory port. This is a deadline test,
not a reconstruction of a hardware STOP log or a full-board run.
"""
from loader_cart1102 import run
from play_cart1424 import OUT as OLD, rom


OUT = OLD.parent / 'nes-window1426'
LOGS = OUT / 'armtriage'
BASE = OLD.parent / 'nes-window1425/astro/overlay/m36'
NEW = OUT / 'astro/guard/m36'


def bench(board, prior):
    core = (board / 'rtl/nes.v').read_text()
    gates = core[core.index('wire wait_eligible='):core.index('assign refresh    = corepause')]
    assert ('!prg_mask[17]' in gates) == bool(prior)
    assert 'bg_pattern_read' in gates
    wait = core[core.index('module nes_sprite_wait1069'):]
    probe = (board / 'nes_probe.sv').read_text()
    assert 'wide && !tv_small && !tv_horizontal,wide,wide || !tv_small' in probe
    assert 'cart_ppu_ready=rom_ppu_valid' in (board / 'nes_live_joint.sv').read_text()
    # Upper-half tag $212D is in both 1425 stage captures. Also test the
    # A17-flipped row. All four bytes differ, including the two planes.
    rows = []
    for game in ('astro', 'dx'):
        data = rom(game).read_bytes()[16+524288:]
        assert len(data) == 262144
        rows.append([data[a] for a in (0x012d1, 0x012d9, 0x212d1, 0x212d9)])
    assert rows[0] == rows[1] and len(set(rows[0])) == 4
    tb = wait + """
module wait1426;
 localparam bit PRIOR=@PRIOR@;
 reg clk=0,reset=1,reply=0,wrong=0,ppumem_read=0;
 always #5 clk=~clk;
 reg cpu_ce=0,cart_ce=0,corepause_active=0,cpu_read=0,cpu_reply=0;
 reg [2:0] div_ppu=1;
 reg [4:0] div_cpu=7;
 reg mr_int=0,prg_allow=0;
 reg [15:0] prg_addr=16'h8100;
 reg [20:0] prg_mask=21'h7ffff;
 reg [21:0] ppumem_addr;
 reg [8:0] cycle=80;
 reg sprite_preview699=0,bg_pattern_read=1;
 wire reset_noSS=reset,ppu_ce=div_ppu==4;
 wire cart_cpu_ready,cart_ppu_ready,sprite_wait,fault,req,trig;
 wire [21:0] request_addr;
 wire [21:0] row=ppumem_addr & 22'h3ffff7;
 wire [7:0] lo=ppumem_addr[17]?8'd@B2@:8'd@B0@;
 wire [7:0] hi=ppumem_addr[17]?8'd@B3@:8'd@B1@;
 wire [7:0] expected=ppumem_addr[3]?hi:lo;
 wire [7:0] pixel;
 wire [3:0] err;
 wire [63:0] context_value;
 @GATES@
 nes_rom_early service(.clk(clk),.reset(reset),.wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),
  .cpu_address_valid(1'b0),.ppu_address_valid(1'b0),
  .cpumem_addr(25'h000100),.cpumem_read(cpu_read),.cpu_sample(cpu_reply),.cpu_valid(cart_cpu_ready),
  .ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
  .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(ppu_ce && ppumem_read),
  .ppu_data(pixel),.ppu_valid(cart_ppu_ready),.rom_ready(!service.busy),.rom_request(req),
  .rom_address(request_addr),.rom_response(reply || cpu_reply),.rom_error(1'b0),
  .rom_response_address(cpu_reply ? 22'h000100 : row ^ (wrong ? 22'h020000 : 22'd0)),
  .rom_data(lo),.chr_plane1(hi),.fault(fault),.error_code(err),
  .fault_context(context_value),.fault_trigger(trig));

 task automatic check(input integer delay_ticks,input bit bad,input bit upper,input bit plane);
  integer i;
  begin
   reset=1;div_ppu=1;ppumem_read=0;reply=0;wrong=bad;
   ppumem_addr=22'h2012d1 | (upper?22'h020000:0) | (plane?8:0);
   repeat(2)@(negedge clk);
   reset=0;ppumem_read=1;#1;
   if(!req || request_addr!==row)$fatal(1,"request %h %h",request_addr,row);
   @(negedge clk);div_ppu=2;
   @(negedge clk);div_ppu=3;#1;
   for(i=0;i<delay_ticks && sprite_wait;i++)@(negedge clk);
   if(i!=(PRIOR ? 0 : (delay_ticks<15?delay_ticks:15)))$fatal(1,"hold %d %d",i,delay_ticks);
   reply=delay_ticks==i;#1;
   if(reply && !bad && (!cart_ppu_ready || pixel!==expected || sprite_wait))$fatal(1,"reply");
   if(reply && bad && cart_ppu_ready)$fatal(1,"wrong A17 accepted");
   @(negedge clk);reply=0;div_ppu=4;#1;
   if(!bad && i<delay_ticks && (!trig || !context_value[63] ||
      context_value[46:25]!==row || context_value[21:0]!==ppumem_addr))$fatal(1,"fault context %h",context_value);
   @(negedge clk);div_ppu=1;
   if(bad ? (!fault || err!=4) : i<delay_ticks ? (!fault || err!=2) :
      fault || !cart_ppu_ready || pixel!==expected)$fatal(1,"guard %d %d",err,i);
   reset=1;ppumem_read=0;@(negedge clk);
   if(fault || req || sprite_wait || cart_ppu_ready)$fatal(1,"stop");
  end
 endtask
 // A real PRG request occupies the single reader before the BG request.
 // Unlike the cap test, the reply arrives on the same edge for both builds,
 // two master clocks after the deferred PPU grant, even if already too late.
 task automatic overlap(input bit upper,input bit plane);
  begin
   reset=1;div_ppu=1;ppumem_read=0;reply=0;wrong=0;
   ppumem_addr=22'h2012d1 | (upper?22'h020000:0) | (plane?8:0);
   repeat(2)@(negedge clk);
   reset=0;cpu_read=1;#1;
   if(!req || request_addr!==22'h000100)$fatal(1,"PRG grant");
   @(negedge clk);cpu_read=0;ppumem_read=1;
   @(negedge clk);div_ppu=2;cpu_reply=1;#1;
   if(!cart_cpu_ready || req || cart_ppu_ready)$fatal(1,"PRG sample");
   @(negedge clk);div_ppu=3;cpu_reply=0;#1;
   if(!req || request_addr!==row || sprite_wait!==!PRIOR)$fatal(1,"BG grant");
   @(negedge clk);if(PRIOR)div_ppu=4;#1;
   if(trig!==PRIOR || sprite_wait!==!PRIOR)$fatal(1,"early sample");
   @(negedge clk);reply=1;#1;
   if(PRIOR ? (!fault || err!=2) : (fault || !cart_ppu_ready || sprite_wait || pixel!==expected))
      $fatal(1,"late BG reply");
   @(negedge clk);reply=0;div_ppu=4;
   @(negedge clk);div_ppu=1;
   if(PRIOR ? (!fault || err!=2) : (fault || !cart_ppu_ready || pixel!==expected))
      $fatal(1,"late BG sample");
   reset=1;ppumem_read=0;@(negedge clk);
  end
 endtask
 initial begin
  for(integer h=0;h<2;h++)for(integer p=0;p<2;p++)begin
   for(integer n=0;n<=16;n++)check(n,0,h,p);
   check(0,1,h,p);
   overlap(h,p);
  end
  // No positive clock edge during combinational exclusion checks.
  @(negedge clk);reset=0;div_ppu=3;ppumem_read=1;#1;
  if(sprite_wait!==!PRIOR)$fatal(1,"wide BG");
  cpu_ce=1;#1;if(sprite_wait)$fatal(1,"cpu_ce");
  cpu_ce=0;cart_ce=1;#1;if(sprite_wait)$fatal(1,"cart_ce");
  cart_ce=0;corepause_active=1;#1;if(sprite_wait)$fatal(1,"pause");
  reset=1;corepause_active=0;@(negedge clk);
  reset=0;cycle=81;#1;if(sprite_wait)$fatal(1,"odd cycle");
  cycle=80;bg_pattern_read=0;#1;if(sprite_wait)$fatal(1,"PPUDATA");
  sprite_preview699=1;#1;if(!sprite_wait)$fatal(1,"sprite");
  sprite_preview699=0;bg_pattern_read=1;ppumem_addr=22'h3a0100;#1;
  if(sprite_wait || req)$fatal(1,"CIRAM");
  reset=1;@(negedge clk);
  reset=0;prg_mask=21'h1ffff;ppumem_addr=22'h2012d1;#1;
  if(!sprite_wait)$fatal(1,"small BG");
  div_ppu=2;#1;if(sprite_wait)$fatal(1,"early divider");
  div_cpu=11;mr_int=1;prg_allow=1;#1;if(!sprite_wait)$fatal(1,"CPU window");
  reset=1;#1;if(sprite_wait)$fatal(1,"reset CPU");
  @(negedge clk);mr_int=0;prg_allow=0;div_cpu=7;div_ppu=3;sprite_preview699=1;reset=0;
  repeat(5)@(negedge clk);
  if(!sprite_wait || !service.busy)$fatal(1,"in-flight hold");
  reset=1;@(negedge clk);
  if(sprite_wait || service.busy || req || fault || cart_ppu_ready)$fatal(1,"in-flight STOP");
  $display("PASS M36 prior=@PRIOR@ A17=0/1 low/high delay=0..16 wrong-address PRG-overlap CPU/cart/sprite STOP");
  $finish;
 end
endmodule
"""
    for i, b in enumerate(rows[0]):
        tb = tb.replace(f'@B{i}@', str(b))
    return tb.replace('@GATES@', gates).replace('@PRIOR@', str(prior))


def test_delay():
    LOGS.mkdir(parents=True, exist_ok=True)
    for prior, board in ((1, BASE), (0, NEW)):
        log = run('delay'+str(prior), board, 'wait1426', bench(board, prior),
                  'nes_rom_service', OUT=LOGS)
        print(next(line for line in log.splitlines() if '# PASS' in line), flush=True)


if __name__ == '__main__':
    test_delay()
