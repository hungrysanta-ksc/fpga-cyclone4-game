"""Gameplay NMI and CHR RAM replay on the UxROM image."""
import sys
import loader_cart1102 as spi
from prepare_cart1110 import OUT,CARTS,GAMES,ARGS,rom,ROOT
from test_cart1102 import seed
from test_cart1105 import test
from play_cart1102 import capture
import probe_surom1085 as r

def scene(key):
    state=seed(key,OUT=OUT)
    # Mesen stopped on the first handler opcode. The active-low NMI edge
    # has already been taken, so T65.SS_2_BACK(35) must match the low pin.
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state
board=OUT/'uorom'

def reference():
    d=OUT/'reference'
    p=d/'tests/nes-functional'
    p.mkdir(parents=True,exist_ok=True)
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2BB",frame,a,v,emu.read(a,m.nesMemory))\n bank=v')
    s=s.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    (p/'play1102.lua').write_text(s)
    previous=r.ROOT
    try:
        r.ROOT=d
        capture('duck',2400,OUT=d,rom=rom)
        # Match the controller setting of the native checkpoint harness.
        following=OUT/'following'
        script=following/'tests/nes-functional/play1102.lua'
        script.parent.mkdir(parents=True,exist_ok=True)
        script.write_text((ROOT/'tests/nes-functional/play1102.lua').read_text().replace(
            ' local dq=@SU@',' if frame>=2400 then emu.setInput({up=true},0); return end\n local dq=@SU@'))
        r.ROOT=following
        capture('duck',2401,OUT=following,rom=rom)
    finally:r.ROOT=previous
    (OUT/'duck.trace').write_bytes((d/'duck.trace').read_bytes())

def registers(*,board=board,OUT=OUT,battery=False,unrom=False,vertical=True):
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
    units+=(board/'cart_nrom.sv').read_text()+'\n'
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=tb.replace(' cart_top dut(',''' bit load;
 bit [63:0] saved;
 wire [63:0] q;
 bit [12:0] lane;
 cart_top dut(.SaveStateBus_Dout(q),.Savestate_MAPRAMAddr(lane),''')
    tb=tb.replace("load(1'b0)","load(load)").replace("wren(1'b0)","wren(load)")
    tb=tb.replace("10'd0","10'd32").replace("64'd0","saved")
    tb+=""" initial begin
  tick();reset=0;tick();if(q!==0)$fatal;
  for(int i=0;i<16;i++)begin
   write_reg('hffc0+i,'hf0+i);
   if(q!==i)$fatal;
   for(int j=0;j<16384;j++)begin
    addr='h8000+j;#1;if(!ok || prg!==i*16384+j)$fatal;
    addr='hc000+j;#1;if(!ok || prg!=='h3c000+j)$fatal;
   end
   for(int k=1;k<8;k++)begin lane=k;#1;if(q!==0)$fatal;end
   lane=0;#1;saved=q;
   write_reg('h8000,15-i);wr=1;load=1;tick();wr=0;load=0;#1;if(q!==i)$fatal;
   write_reg('h7fff,0);if(q!==i || ok)$fatal;
  end
  for(int i=0;i<12288;i++)begin
   ppu=i;#1;
   if(!ca || a10!==ppu[10])$fatal;
   if(i<8192 && (chr!=='h200000+i || hint!==chr))$fatal;
   if(i>=8192 && chr!=='h3a0000+(i&2047))$fatal;
  end
  reset=1;tick();if(q!==0)$fatal;
  $display("PASS MMC mapper 2 all 16 banks, CHR RAM, vertical CIRAM, save lanes and restore priority");
  $finish;
 end
endmodule"""
    if battery:
        tb=tb.replace("if(q!==i || ok)", "if(q!==i || !ok)").replace('  reset=1;tick();if(q',"""  for(int i=0;i<8192;i++)begin
    addr='h6000+i;wr=1;#1;
    if(!ok || prg!=='h3c0000+i || dut.prg_conflict)$fatal;
    wr=0;#1;if(!ok || prg!=='h3c0000+i)$fatal;
    addr='h8000+i;wr=1;#1;if(!dut.prg_conflict || ok)$fatal;
  end
  reset=1;tick();if(q""")
    if unrom:
        assert not battery
        tb=tb.replace('i<16;','i<8;').replace("'h3c000+j","'h1c000+j").replace('all 16 banks','all 8 banks')
        if not vertical:
            tb=tb.replace('a10!==ppu[10]','a10!==ppu[11]').replace('(i&2047)','((i&1023)|((i>>1)&1024))').replace('vertical CIRAM','horizontal CIRAM')
    spi.run('registers-'+board.name,board,'cart1104_tb',units+tb,'',OUT=OUT)

def loader(*,board=board,OUT=OUT,size=262144):
    tb=(spi.TESTS/'ff3_load_count_tb.sv').read_text().replace('524288',str(size))
    tb=tb.replace('START and retained STOP length','START and retained restart, STOP')
    tb=tb.replace('  $display("PASS FF3','''  start=1;@(negedge clk);start=0;
  wait(run_enable);@(negedge clk);stop=1;@(negedge clk);stop=0;
  repeat(8)@(negedge clk);if(fault || run_enable || !loaded || count!=BYTES)$fatal;
  $display("PASS UxROM''')
    spi.run('loader-'+board.name,board,'ff3_load_count_tb',tb,'nes_rom_loader',OUT=OUT)

def display(*,board=board,OUT=OUT,key='duck',edition=1110,scene=scene):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    assert scene(key)[784:8976]==(OUT/(key+'-gameplay.bin')).read_bytes()[784:8976]
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run(f'replay-{edition}-{key}',board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

if __name__=='__main__':
    for key in sys.argv[1:] or ['registers','loader','duck','display']:
        if key=='capture':reference()
        elif key=='registers':registers()
        elif key=='display':display()
        elif key=='loader':loader()
        else:test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
