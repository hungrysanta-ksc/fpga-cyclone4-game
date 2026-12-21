# SPDX-License-Identifier: MIT
"""Exercise the installed cart RTL side-by-side with its replacement."""
import sys
from prepare_boards1354 import OUT,TREE,EEP,FCG
from play_boards1354 import CARTS
import loader_cart1102 as spi


def compare(root,name,*,tree=TREE,carts=CARTS,reference_tree=None):
    band=name in ('b159','b159x')
    serial=band or name=='b16e'
    old=reference_tree or (EEP if serial else FCG)
    mask=(1<<carts[name][1])-1
    chr_mask=(1<<carts[name][2])-1
    reference=(old/'cart_nrom.sv').read_text().replace('module cart_top(', 'module reference_cart(')
    tb=reference+"""
module bandai_diff;
 bit clk,ce,reset,paused,load,we,wr;
 bit [15:0] addr;
 bit [13:0] ppu;
 bit [7:0] v;
 bit [63:0] data;
 bit [9:0] wordaddr;
 bit [12:0] lane;
 wire [24:0] phys[0:1];
 wire [21:0] hint[0:1],pattern[0:1];
 wire [7:0] dq[0:1],byteout[0:1];
 wire irq[0:1],a10[0:1],allow[0:1],drive[0:1],commit[0:1];
 wire [63:0] result[0:1];
"""
    for i in (0,1):
        tb+=('reference_cart prior(' if not i else 'cart_top merged(')
        if i or (reference_tree and not band):tb+=f".fcg_eeprom(1'b{int(serial)}),"
        tb+=f".flags(64'd{159 if band else 16}),"
        tb+=f"""
 .prg_mask(21'd{mask}),.chr_mask(20'd{chr_mask}),.ce(ce),.cpu_ce(ce),.clk(clk),
 .reset(reset),.paused(paused),.prg_ain(addr),.prg_din(v),.prg_write(wr),
 .prg_allow(allow[{i}]),.prg_aout(phys[{i}]),.chr_ain_orig(ppu),.chr_aout(pattern[{i}]),
 .prg_bus_write(drive[{i}]),.prg_dout(dq[{i}]),.prg_from_ram(8'he7),
 .mapper_data_in(8'ha5),.mapper_prg_write(commit[{i}]),.mapper_data_out(byteout[{i}]),
 .game158_preview_write(wr),.game148_hint_logic(ppu),.game148_hint_physical(hint[{i}]),
 .irq(irq[{i}]),.vram_a10(a10[{i}]),.SaveStateBus_load(load),.SaveStateBus_Adr(wordaddr),
 .SaveStateBus_wren(we),.SaveStateBus_rst(1'b0),.SaveStateBus_Din(data),
 .Savestate_MAPRAMAddr(lane),.SaveStateBus_Dout(result[{i}]));
"""
    tb+="""
 int samples;
 task automatic compare_all;
  #1;
  if({phys[0],hint[0],pattern[0],irq[0],a10[0],allow[0],drive[0],commit[0],result[0]}!==
     {phys[1],hint[1],pattern[1],irq[1],a10[1],allow[1],drive[1],commit[1],result[1]} ||
     (drive[0] && dq[0]!==dq[1]) || (commit[0] && byteout[0]!==byteout[1]))
    $fatal(1,"legacy mismatch addr=%h word=%0d lane=%0d sample=%0d",addr,wordaddr,lane,samples);
  samples++;
 endtask
 task automatic tick;
  compare_all();clk=1;compare_all();clk=0;
 endtask
 initial begin
  reset=1;#1;clk=1;#1;clk=0;reset=0;
  for(int n=0;n<65536;n++)begin
    addr=n;ppu=n*173;v=(n>>4)^n;ce=1;wr=1;
    wordaddr=32+((n>>3)&3);lane=n&7;
    tick();wr=0;compare_all();
  end
  for(int n=0;n<256;n++)begin
    paused=1;we=1;load=1;
    for(int j=0;j<3;j++)begin
      wordaddr=32+j;data=64'h8172c34655a697e8*n+j;
      tick();
    end
    we=0;load=0;
    for(int j=0;j<3;j++)for(int k=0;k<8;k++)begin
      wordaddr=32+j;lane=k;compare_all();
    end
    paused=0;
    for(int j=0;j<16;j++)begin
      addr=(n[0]?'h8000:'h6000)+j;v=n;wr=1;tick();wr=0;tick();
    end
  end
  $display("PASS old/new cart outputs, all addresses, 256 restores, samples=%0d",samples);
  $finish;
 end
endmodule
"""
    spi.run('diff-'+name,root/tree,'bandai_diff',tb,'cart_nrom',OUT=root)


def frieza(root):
    from test_boards1311 import run,display,change
    from play_boards1354 import CAP,GAMES,rom
    import test_cart1143 as battle
    battle.OUT=CAP/'battle'
    def adapt(tb):
        tb=change(tb,'nes_probe core(', "nes_probe core(.fcg_eeprom(1'b1),.fcg_small(1'b0),")
        return change(tb,'nes_rom_early service(', "nes_rom_early service(.fcg_small(1'b0),")
    games={'battle':(TREE,GAMES['z3'][1])}
    run('battle',OUT=root,GAMES=games,CARTS={TREE:CARTS['b16e']},seed=lambda _:battle.scene('z3'),
        rom=lambda _:rom('z3'),adapt=adapt,pins_only=True,record_trace=True)
    display('battle',OUT=root,GAMES=games,edition=1354)


if __name__=='__main__':
    if 'battle' in sys.argv:frieza(OUT/sys.argv[1])
    for name in CARTS:compare(OUT/sys.argv[1],name)
