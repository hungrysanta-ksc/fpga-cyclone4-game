"""Compare VRC register wiring against Mesen. Test actual gameplay checkpoints."""
from prepare_cart1118 import *
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import struct,sys

def registers(key):
    raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
    trace,irq=raw.split(b'IRQSTATE',1)
    m=dict(s.split('=',1) for s in irq.decode().splitlines() if s.startswith('mapper.'))
    def get(k):
        v=m['mapper.'+k]
        return int(v=='true') if v in ('true','false') else int(v)
    short=key=='twin'
    mirror=1
    regs=[0]*8
    for _,a,v in struct.iter_unpack('<HHB',trace):
        port=a if short else a>>2
        if a>>12==9 and (short or not port&1):mirror=v&(1 if short else 3)
        if 11<=a>>12<=14:
            i=(a>>12)*2-22+(port&1)
            shift=(port&2)*2
            regs[i]=(regs[i]&~(15<<shift))|((v&15)<<shift)
    for i,v in enumerate(regs):
        assert v==(get(f'loCHRRegs{i}')|(get(f'hiCHRRegs{i}')<<4))&255
        assert get(f'chrMemoryOffset{4*i}')==(v>>int(short))*1024
    assert not get('irq.irqEnabled')
    ctrl=get('prgReg0')|(get('prgReg1')<<5)|(get('prgMode')<<10)|(mirror<<11)
    ctrl|=get('irq.irqReloadValue')<<13 | get('irq.irqCounter')<<21 | get('irq.irqPrescalerCounter')<<29
    ctrl|=get('irq.irqEnabledAfterAck')<<39 | get('irq.irqCycleMode')<<40
    return ctrl,bytes(regs),get('latch')

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    struct.pack_into('<Q8sQ',state,33*8,*registers(key))
    return state

def gameplay(key):
    name=GAMES[key][0]
    test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
    display(key,OUT=OUT,GAMES=GAMES,edition=1118)

def adjacent():
    from test_cart1102 import run
    from shutil import copyfile
    key='tmnt_next'
    for fn in ['tmnt.trace','tmnt-raw.trace','following/tmnt.png','following/tmnt.trace']:
        copyfile(OUT/'adjacent'/fn,OUT/fn.replace('tmnt',key))
    params=dict(ARGS,rom=lambda _:rom('tmnt'),GAMES={**GAMES,key:GAMES['tmnt']})
    run(key,seed=scene,pins_only=True,**params)
    display(key,OUT=OUT,GAMES=params['GAMES'],edition=1118)

def extras():
    for name in CARTS:
        b=OUT/name
        tb=(spi.TESTS/'cart1118_tb.sv').read_text().replace('@SHORT@',str(int(name=='vrc2a')))
        spi.run('registers-'+name,b,'cart1118_tb',(b/'cart_nrom.sv').read_text()+'\n'+tb,'',OUT=OUT)
        spi.loader(name,OUT=OUT,CARTS=CARTS)
if __name__=='__main__':
    for k in sys.argv[1:] or [*GAMES,'adjacent','extras']:
        if k=='extras':extras()
        elif k=='adjacent':adjacent()
        else:gameplay(k)
