"""Run five live NMI seeds, save/STOP/restore and recheck the captured display."""
from play_cart1151 import *
from test_cart1102 import seed
from test_cart1102 import run
import loader_cart1102 as spi
import traceback

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8]&16
    state[2*8+4]&=~8
    return state

def replay(key,board,prefix):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    spi.run(prefix+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

import hashlib
SAMPLES=[1,7,29,39]
SAVE=37
def trial(i):
    key='dq3'+str(i)
    name=GAMES['dq3'][0]
    buttons=pad('dq3',60*i)
    run(key,OUT=OUT,CARTS=CARTS,GAMES={key:GAMES['dq3']},rom=lambda _:rom("dq3"),seed=scene,buttons=buttons,pins_only=i!=SAVE)
    if i==SAVE:
        spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name=name,scene=key,words=len(scene(key))//8)
        for tool in ('vlib','vlog','vsim'):
            (OUT/f'checkpoint-{tool}.log').replace(OUT/f'{key}-checkpoint-{tool}.log')
    replay(key,OUT/name,'replay-1151-')
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{60*i} {buttons} {hashlib.sha256(pins).hexdigest()}')

def loader():
    tb=(spi.TESTS/'namco1099_loader.sv').read_text().replace("8'h92","8'hb5").replace(".short_prg(short_prg),","")
    tb=tb.replace('half<=1','half<=0').replace("prg=half?'h20000:'h40000;n=prg*2;","prg='h80000;n=prg;")
    tb=tb.replace("edge_write(prg-1);edge_write(prg);edge_write(prg+8);","edge_write('h3ffff);edge_write('h40000);")
    tb=tb.replace("21'h100000","21'h40000").replace('PASS N163','PASS m5s')
    tb=tb.replace("b[6]=crc;","b[6]=crc ^ bad_crc;").replace("byte rx[8];","byte rx[8]; bit bad_crc=0;")
    tb=tb.replace("n=prg;", """n=prg;
   restart();bad_crc=1;packet('h60,0,2);bad_crc=0;
   if(!spi_failed || ready || running)$fatal(1,"bad CRC");""")
    tb=tb.replace("16'ha6a6","16'ha65b").replace("rx[3]!==8'ha6","rx[3]!==expected")
    tb=tb.replace("packet('h68,address,8'ha6);","packet('h68,address,expected);")
    tb=tb.replace("task automatic readback(input int address);","""task automatic readback(input int address);
  byte expected;
  expected=address[0]?8'h5b:8'ha6;""")
    tb=tb.replace("readback(0);","""readback(0);readback(1);
   @(negedge clk);endpoint.check_next='h3ffff;
   readback('h3ffff);readback('h40000);""")
    spi.run('loader-m5s',OUT/'m5s','namco1099_loader',tb,'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi',OUT=OUT)

def registers():
    b=OUT/'m5s'
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' task reload')[0].replace('@SHORT@','0')
    tb=tb.replace('.Savestate_MAPRAMAddr(', ".Savestate_MAPRAMactive(1'b0),.Savestate_MAPRAMAddr(")
    tb+="""
 initial begin
  tick();reset=0;addr='hfffc;#1;
  if(!ok || prg!=='h7fffc)$fatal(1,"vector");
  put('h5100,1);put('h5117,'hbe);
  for(int i=0;i<128;i++)begin
   put('h5115,128|i);
   for(int q=0;q<4;q++)begin
    addr='h8000+q*8192+'h1fff;#1;
    if(!ok || prg!==((q<2 ? (i&62) : 60)+q)*8192+8191)$fatal(1,"PRG %h",prg);
   end
  end
  addr='h7fff;wr=1;#1;if(ok)$fatal(1,"protected");
  put('h5102,2);put('h5103,1);
  addr='h7fff;wr=1;#1;if(!ok || prg!=='h3c1fff)$fatal(1,"RAM");
  put('h5104,2);put('h5c00,'h96);put('h5fff,'h37);
  addr='h5c00;tick();if(!drive || dout!=='h96)$fatal(1,"ExRAM start");
  addr='h5fff;tick();if(!drive || dout!=='h37)$fatal(1,"ExRAM end");
  put('h5105,'h44);
  for(int i=0;i<4;i++)begin
   ppu='h2000+i*1024;#1;if(a10!==i[0])$fatal(1,"mirror");
  end
  for(int i=0;i<8192;i++)begin
   ppu=i;#1;if(chr!=='h200000+i || hint!==chr)$fatal(1,"CHR");
  end
  $display("PASS MMC5 vector, 512 PRG windows, RAM protection, ExRAM, mirroring, 8192 CHR addresses");
  $finish;
 end
endmodule
"""
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-m5s',b,'cart1118_tb',units+tb,'',OUT=OUT)

if __name__=='__main__':
    failures=[]
    for key in sys.argv[1:] or ['loader','registers',*map(str,[SAVE,*SAMPLES])]:
        try:
            if key=='loader':loader()
            elif key=='registers':registers()
            else:trial(int(key))
        except Exception:
            failures.append(key)
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
    if failures:raise RuntimeError(failures)
