from play_cart1146 import *
from test_cart1102 import run,seed

from test_cart1105 import test
from verify_cart1146 import SAMPLES,SAVE
import traceback,struct,hashlib
import loader_cart1102 as spi
def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    ctrl,c0,c1,p,_,_,low,high=row[19:]
    if key.startswith('yoshi'):
        assert ctrl&16 and (c0&7,c1&7)==(low,high)
        word=ctrl|(c0<<5)|(c1<<10)|(p<<15)|(16<<20)
    else:
        # Use resolved PPU and CPU pages. The last raw write can lose bits on the bus.
        assert not (row[14]&1 or low&1) and high==low+1
        word=(low<<1)|(row[14]>>1)
    struct.pack_into('<Q',state,33*8,word)
    state[20]&=~8
    return state

def trial(key,full):
    game=next(game for game in GAMES if key.startswith(game))
    games={key:GAMES[game]}
    args=dict(OUT=OUT,CARTS=CARTS,GAMES=games,rom=lambda _:rom(game))
    frame=int((OUT/(key+'.trace')).read_bytes().split(b' ',1)[0])
    # Match the controller at the sampled NMI.
    buttons=pad(game,frame)
    if full:
        test(key,OUT=OUT,CARTS=CARTS,GAMES=games,scene=scene,ARGS=dict(args,buttons=buttons))
    else:
        alias=key+'sync'
        (OUT/(alias+'.trace')).write_bytes((OUT/(key+'.trace')).read_bytes())
        args['GAMES']={alias:GAMES[game]}
        run(alias,seed=scene,pins_only=True,buttons=buttons,**args)
        (OUT/(key+'-pins.txt')).write_bytes((OUT/(alias+'-pins.txt')).read_bytes())
    display(key,OUT=OUT,GAMES=games,edition=1146)
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{frame} {buttons} {hashlib.sha256(pins).hexdigest()}')

from test_cart1115 import display

def backdrop():
    # Reuse the identical post-PPU stream for the previous and new capture logic.
    key='yoshi35'
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    def replay(name,board,body):
        return spi.run(name,board,'replay1106',body,files,OUT=OUT,pins=OUT/(key+'-pins.txt'))
    before=replay('prior-yoshi35',OUT.with_name('nes-cart1128')/'s1rom',tb)
    assert 'valid=0 errors=0000000 patcherr=08' in before
    replay('replay-1146-yoshi35',OUT/'ser32',tb)
    # Change pixel 255 of a single disabled line. It must use a raw slot.
    guard=tb.replace('dot=x;color=rgb;', "dot=x;color=rgb ^ ((y==230 && x==257)?6'd1:6'd0);")
    assert guard!=tb
    altered=replay('lastpixel-yoshi35',OUT/'ser32',guard)
    assert 'PATCH y=222 mask=00' in altered and 'valid=1 errors=0000000 patcherr=00' in altered

def registers(name):
    b=OUT/name
    tb=(spi.TESTS/'cart1104_tb.sv').read_text()
    if name=='ser32':
        tb=tb.replace('@MMC1@','1').replace('4096*(mode?(k?31-i:i):((i&30)+k))','4096*((mode?(k?31-i:i):((i&30)+k))&7)').replace("hint!=='h210000","hint!=='h200000")
    else:
        bus=next(l for l in (b/'rtl/nes.v').read_text().splitlines() if l.startswith('assign prg_din ='))
        tb=tb.split(' initial begin')[0].replace('.prg_din(data)','.prg_din(prg_din)').replace(' cart_top dut(','''
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 '''+bus+'''
 cart_top dut(.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),''')
        tb+='''
 initial begin
  tick();reset=0;tick();
  for(int i=0;i<256;i++)for(int j=0;j<256;j++)begin
   addr='hff80;data=i;cpumem_din=j;ppu=321;preview=1;#1;
   if(!prg_conflict || hint!==('h200000+((i&j)>>4)*8192+321))$fatal(1,"preview");
   wr=1;tick();wr=0;preview=0;#1;
   if(prg!==(((i&j)&3)*32768+'h7f80) || chr!==hint || ca)$fatal(1,"bank");
  end
  for(int i=0;i<4096;i++)begin
   ppu='h2000+i;#1;
   if(a10!==ppu[10] || chr!=='h3a0000+i%2048)$fatal(1,"vertical");
  end
  $display("PASS Color Dreams 65536 conflict writes, PRG, CHR, vertical");$finish;
 end
endmodule'''
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-'+name,b,'cart1104_tb',units+tb,'',OUT=OUT)

if __name__=='__main__':
    failed=[]
    samples=[("" if i==SAVE[g] else "+")+g+str(i) for g in GAMES for i in SAMPLES[g]]
    for key in sys.argv[1:] or ["registers",*CARTS,*samples,"backdrop"]:
        try:
            if key=='registers':
                for name in CARTS:registers(name)
            elif key=='backdrop':backdrop()
            elif key in CARTS:spi.loader(key,OUT=OUT,CARTS=CARTS)
            else:trial(key.lstrip('+'),not key.startswith('+'))
        except Exception:
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
            failed.append(key)
    if failed:raise RuntimeError(failed)
