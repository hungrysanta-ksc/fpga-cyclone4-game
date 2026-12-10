from play_cart1148 import *
from test_cart1102 import run,seed

from test_cart1105 import test
from verify_cart1148 import SAMPLES,SAVE
import traceback,struct,hashlib
import loader_cart1102 as spi
def scene(key,*,OUT=OUT,CARTS=CARTS,GAMES=GAMES):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    game=next(g for g in GAMES if key.startswith(g))
    trace=(OUT/(game+'.states')).read_text().split('FRAME '+str(row[0])+'\n')[1].split('FRAME ')[0]
    m=dict(l.split('=',1) for l in trace.splitlines())
    def get(k):
        v=m['mapper.'+k]
        return int(v=='true') if v in ('true','false') else int(v)
    mask=(1<<(CARTS[GAMES[game][0]][2]-10))-1
    for i,v in enumerate(row[19:]):
        assert get(f'chrMemoryOffset{4*i}')==(v&mask)*1024
    assert not get('irq.irqEnabled')
    ctrl=get('prgReg0')|(get('prgReg1')<<5)|(get('prgMode')<<10)|(row[10]<<11)
    ctrl|=get('irq.irqReloadValue')<<13 | get('irq.irqCounter')<<21 | (get('irq.irqPrescalerCounter')&511)<<29
    ctrl|=get('irq.irqEnabledAfterAck')<<39 | get('irq.irqCycleMode')<<40
    struct.pack_into('<Q8s',state,33*8,ctrl,bytes(row[19:]))
    state[20]&=~8
    return state

def trial(key,full,*,OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom,pad=pad,scene=scene,edition=1148):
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
    display(key,OUT=OUT,GAMES=games,edition=edition)
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{frame} {buttons} {hashlib.sha256(pins).hexdigest()}')

from test_cart1115 import display

def registers(name,*,OUT=OUT,short=None,a0=4,a1=8):
    b=OUT/name
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().replace('@SHORT@',str(int(name=='v23s' if short is None else short)))
    tb=tb.replace('SHORT?1:4',str(a1)).replace('SHORT?2:8',str(a0)).replace('>>SHORT','&(SHORT?127:255)')
    tb=tb.replace('!SHORT && m[1]','m[1]').replace('latch/IRQ','RAM/IRQ')
    tb=tb[:tb.index('  if(SHORT)begin')]+'''  begin
   for(int i=0;i<8192;i++)begin
    addr='h6000+i;#1;if(!ok || drive || prg!=='h3c0000+i)$fatal(1,"work RAM");
   end
'''+tb[tb.index("   put('h9004,2)"):]
    tb=tb.replace('.Savestate_MAPRAMAddr(','.Savestate_MAPRAMactive(restore || regnum==33),.Savestate_MAPRAMAddr(')
    tb=tb.replace("  for(int m=0;m<4;m++)begin","""  regnum=0;
  // Check every reachable phase across a checkpoint. The modulo-512
  // addition in the larger board must match the two-branch divider.
  for(int t=1;t<=341;t++)begin
   reload(32,(64'd1<<38)|(64'(t)<<29));tick();capture_control();
   if(saved_ctrl[37:29] !== (t<=3 ? t+338 : t-3) ||
      saved_ctrl[28:21] !== (t<=3))$fatal(1,"phase %d",t);
  end
  reload(32,64'd31);
  for(int m=0;m<4;m++)begin""")
    tb=tb.replace('9004,2',f'900{a1:x},2')
    tb=tb.replace("prg!=='h3c000)","prg!==(SHORT?'h1c000:'h3c000))").replace("prg!=='h3e000)","prg!==(SHORT?'h1e000:'h3e000))")
    tb=tb.replace('RAM/IRQ','RAM/IRQ 341 phases')
    tb=tb.replace('hf004','hCTRL').replace('hf008',f'hf00{a0:x}').replace('hCTRL',f'hf00{a1:x}').replace('hf00c',f'hf00{a1|a0:x}')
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
