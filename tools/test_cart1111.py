"""Gameplay NMI and CHR ROM replay on the CNROM image."""
import sys
import loader_cart1102 as spi
from prepare_cart1111 import OUT,CARTS,GAMES,ARGS,rom,ROOT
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
board=OUT/'cn128'

def reference():
    d=OUT/'reference'
    p=d/'tests/nes-functional'
    p.mkdir(parents=True,exist_ok=True)
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2BB",frame,a,v,emu.read(a,m.nesMemory))\n bank=v & emu.read(a,m.nesMemory)')
    s=s.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    (p/'play1102.lua').write_text(s)
    previous=r.ROOT
    try:
        r.ROOT=d
        capture('friday',2400,OUT=d,rom=rom)
        # Match the controller setting of the native checkpoint harness.
        following=OUT/'following'
        script=following/'tests/nes-functional/play1102.lua'
        script.parent.mkdir(parents=True,exist_ok=True)
        script.write_text((ROOT/'tests/nes-functional/play1102.lua').read_text().replace(
            ' local dq=@SU@',' if frame>=2400 then emu.setInput({up=true},0); return end\n local dq=@SU@'))
        r.ROOT=following
        capture('friday',2401,OUT=following,rom=rom)
    finally:r.ROOT=previous
    (OUT/'friday.trace').write_bytes((d/'friday.trace').read_bytes())

def registers():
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
    bus=next(line for line in (board/'rtl/nes.v').read_text().splitlines() if line.startswith('assign prg_din ='))
    tb=tb.replace(' cart_top dut(',''' wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 '''+bus+'''
 cart_top dut(.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),''')
    tb=tb.replace('.prg_din(data)','.prg_din(prg_din)')
    tb+=""" initial begin
  tick();reset=0;tick();if(q!==0)$fatal;
  for(int i=0;i<32768;i++)begin
   addr='h8000+i;#1;if(!ok || prg!==i || !prg_conflict)$fatal;
  end
  for(int i=0;i<16;i++)begin
   for(int j=0;j<16;j++)begin
    addr='h8000+j;cpumem_din=j;data=i;preview=1;ppu='h123;#1;
    if(hint!==('h200123+8192*(i&j)))$fatal;
    write_reg('h8000+j,i);preview=0;#1;if(q!==(i&j))$fatal;
   end
   for(int k=1;k<8;k++)begin lane=k;#1;if(q!==0)$fatal;end
   lane=0;#1;saved=q;
   write_reg('hffff,15-i);wr=1;load=1;tick();wr=0;load=0;#1;if(q!==i)$fatal;
   write_reg('h7fff,0);if(q!==i || ok || prg_conflict)$fatal;
   for(int k=0;k<8192;k++)begin
    ppu=k;#1;
    if(ca || chr!==('h200000+i*8192+k) || hint!==chr)$fatal;
   end
  end
  for(int i=8192;i<12288;i++)begin
   ppu=i;#1;if(a10!==ppu[10] || chr!=='h3a0000+(i&2047))$fatal;
  end
  reset=1;tick();if(q!==0)$fatal;
  $display("PASS MMC mapper 3 all 256 conflict pairs, PRG, 16 CHR pages, vertical CIRAM, save and restore");
  $finish;
 end
endmodule"""
    spi.run('registers-cn128',board,'cart1104_tb',units+tb,'',OUT=OUT)

def loader():
    spi.loader('cn128',OUT=OUT,CARTS=CARTS)
    tb=(spi.TESTS/'ff3_load_count_tb.sv').read_text().replace('BYTES=524288, PRG_BYTES=524288',
                                                           'BYTES=163840, PRG_BYTES=32768')
    tb='\x60define TEST_MIXED_PINS\n'+tb.replace('PASS FF3','PASS CN128')
    spi.run('count-cn128',board,'ff3_load_count_tb',tb,'nes_rom_loader',OUT=OUT)

def display():
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('replay-1111-friday',board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/'friday-pins.txt')

if __name__=='__main__':
    for key in sys.argv[1:] or ['registers','loader','friday','display']:
        if key=='capture':reference()
        elif key=='registers':registers()
        elif key=='display':display()
        elif key=='loader':loader()
        else:test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
