"""VRC7b stage replay and cartridge tests."""
from play_cart1150 import *
from test_cart1148 import trial,spi,traceback
from test_cart1102 import seed
import struct
from verify_cart1150 import SAMPLES,SAVE

def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    trace=(OUT/'tiny2.states').read_text().split('FRAME '+str(row[0])+'\n')[1].split('FRAME ')[0]
    m=dict(l.split('=',1) for l in trace.splitlines())
    def get(k):
        v=m['mapper.'+k]
        return int(v=='true') if v in ('true','false') else int(v)
    assert not get('irq.irqEnabled') and get('page3')==31
    assert get('controlFlags')&3==row[10] and not get('controlFlags')&128
    for i,v in enumerate(row[19:]):assert get(f'chrMemoryOffset{4*i}')==v*1024
    ctrl=get('page0')|(get('page1')<<5)|(row[10]<<10)|(get('page2')<<41)
    ctrl|=get('irq.irqReloadValue')<<12 | get('irq.irqCounter')<<20 | (get('irq.irqPrescalerCounter')&511)<<28
    ctrl|=get('irq.irqEnabledAfterAck')<<38 | get('irq.irqCycleMode')<<39
    struct.pack_into('<Q8s',state,33*8,ctrl,bytes(row[19:]))
    state[20]&=~8
    return state

trial=partial(trial,OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom,pad=pad,scene=scene,edition=1150)

def registers(name):
    b=OUT/name
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().replace('@SHORT@','0')
    tb=tb.replace("put('h8fff,i);put('hafff,31-i);",'''put('h8000,i+32);put('h8008,31-i);put('h9000,i^17);
   addr='hc000;#1;if(prg!==((i^17)<<13))$fatal(1,"PRG 2");''')
    tb=tb[:tb.index("   a='hb000")]+'''   a='ha000+((r>>1)<<12)+(r&1)*8;
   for(int v=0;v<256;v++)preview_bank(a,v,v);
  end
''' +tb[tb.index('  reload(33,'):]
    tb=tb.replace("put('h9000,m);","put('he000,m);")
    tb=tb[:tb.index('  if(SHORT)begin')]+'''  begin
   for(int e=0;e<2;e++)begin
    put('he000,e<<7);
    for(int i=0;i<8192;i++)begin
     addr='h6000+i;#1;
     if(ok!==e[0] || drive || (e && prg!=='h3c0000+i))$fatal(1,"work RAM");
    end
   end
   put('h9000,17);capture_control();
   put('he000,0);put('h9000,3);reload(32,saved_ctrl);
   addr='h6000;#1;if(!ok)$fatal(1,"RAM enable restore");
   addr='hc000;#1;if(prg!==(17<<13))$fatal(1,"PRG restore");
   for(int t=1;t<=341;t++)begin
    reload(32,(64'd1<<37)|(64'(t)<<28));tick();capture_control();
    if(saved_ctrl[36:28] !== (t<=3 ? t+338 : t-3) ||
       saved_ctrl[27:20] !== (t<=3))$fatal(1,"phase %d",t);
   end
   reload(32,0);
   put('he008,254);put('hf000,6);
''' +tb[tb.index('   tick();if(irq)$fatal(1,"early CPU IRQ")'):]
    tb=tb.replace("hf004","hf000").replace('hf00c','hf008').replace('latch/IRQ','RAM/IRQ 341 phases')
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-'+name,b,'cart1118_tb',units+tb,'',OUT=OUT)

if __name__=='__main__':
    failed=[]
    samples=[("" if i==SAVE[g] else "+")+g+str(i) for g in GAMES for i in SAMPLES[g]]
    for key in sys.argv[1:] or ["registers",*CARTS,*samples]:
        try:
            if key=='registers':
                for name in CARTS:registers(name)
            elif key in CARTS:spi.loader(key,OUT=OUT,CARTS=CARTS)
            else:trial(key.lstrip('+'),not key.startswith('+'))
        except Exception:
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
            failed.append(key)
    if failed:raise RuntimeError(failed)
