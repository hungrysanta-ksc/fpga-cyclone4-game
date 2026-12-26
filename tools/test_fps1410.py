# SPDX-License-Identifier: MIT
"""Questa CPU, PPU and production capture replay at real reference NMI boundaries."""
import sys,traceback,shutil
from unittest.mock import patch
from play_fps1410 import rom,slot,BASE,OUT,struct
import test_fps1408 as scene
import loader_cart1102 as spi
from test_cart1102 import run,seed
from test_cart1112 import display

def japanese(key,ref,live,trial):
    # The supplied save already initialized 8192 bytes. Count only writes
    # made after resuming and preserve the shadow of bytes not rewritten.
    state=(ref/'state').read_bytes()
    data,pattern,count=state[:-8196],state[-8196:-4],int.from_bytes(state[-4:],'little')
    assert len(data.split(b'\n',1)[1])==21804 and 0<count and data[-9216:-1024]==pattern
    live.mkdir(exist_ok=True)
    if not (live/'b153').exists():shutil.copytree(trial/'b153',live/'b153')
    (live/'cocoron.trace').write_bytes(data[:-1024]+b'\x89PNG')
    payload=seed('cocoron',OUT=live)
    regs={a:v for _,a,v in struct.iter_unpack('<HHB',(ref/'events').read_bytes())}
    def bank(i):return regs[0x8000+i]
    outer=sum((bank(i)&1)<<i for i in range(8))
    latch=bank(11)|(bank(12)<<8)
    struct.pack_into('<Q',payload,264,latch|(latch<<16)|((bank(10)&1)<<32)|((bank(8)&15)<<34)|((bank(9)&3)<<38)|(((bank(13)>>5)&1)<<40)|(outer<<41))
    payload[20]&=~8
    assert payload[784:8976]==pattern
    (live/(key+'.bin')).write_bytes(payload)
    run('cocoron',OUT=live,CARTS={'b153':(0xba,19,13,1)},GAMES={'cocoron':('b153',0)},
        rom=lambda _:rom('jp'),seed=lambda _:payload,buttons=0,record_trace=True,pins_only=True,
        adapt=lambda tb:tb.replace("sample1106={core.native_addr_write,pq,core.scanline","sample1106={core.scanline"))
    shutil.copyfile(live/'cocoron-pins.txt',live/(key+'-pins.txt'))

def take(k):
    root=OUT/k
    root.mkdir(exist_ok=True)
    game=k.rstrip('0123456789')
    tree=dict(jk='m5j',jp='b153',adv='m5a')[game]
    old=BASE/(tree+'01')
    trial=old if game=='adv' else OUT/(tree+'01')
    prefix={'jk':'jkb','jp':'jpa'}[game] if game!='adv' else None
    ref=(OUT/prefix if prefix else BASE.parent/'nes-window1408')/'ref'/k
    live=root/'live'
    pins=live/(k+'-pins.txt')
    def instrument(key,**args):
        args.update(buttons=0,pins_only=True,record_trace=True)
        (live/(k+'.bin')).write_bytes(args['seed'](key))
        run(key,**args)
        if k!=key:shutil.copyfile(live/(key+'-pins.txt'),pins)
    if not pins.exists() and game=='jp':japanese(k,ref,live,trial)
    if not pins.exists():
        if not (root/'ref'/k).exists():shutil.copytree(ref,root/'ref'/k)
        with patch.object(scene,'OUT',root),patch.object(scene,'run',instrument):
            scene.replay(k,trial,'live')
    simulate=spi.run
    def bind(n,b,t,sv,*a,**kw):
        if game=='adv':sv=sv.replace('.snapshot_conflict(', ".mz_ext(1'b1),.snapshot_conflict(")
        return simulate(n,b,t,sv,*a,**kw)
    with patch.object(spi,'run',bind):
        display(k,OUT=live,name=tree,edition=1410)
        if game!='adv':display(k,OUT=live,name=old/tree,edition=1409)

if __name__=='__main__':
    bad=[]
    for key in sys.argv[1:]:
        try:
            take(key)
            print('PASS',key,flush=True)
        except Exception:
            traceback.print_exc()
            bad.append(key)
    if bad:raise SystemExit(str(bad))
