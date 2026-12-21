# SPDX-License-Identifier: MIT
from replay_boards1360 import T,slot,rom,OUT
import shutil,sys
from play_boards1359 import CARTS
from test_cart1102 import run
from test_cart1112 import scene
from test_boards1359 import replay,change
def seed(k):
    if len(k)==1:return slot(k)
    snap=(T/(k+'.snap')).read_bytes()
    data=snap.rsplit(b'HISTORY',1)[0]
    (T/'reference').mkdir(exist_ok=True)
    (T/'reference'/(k+'.trace')).write_bytes(snap)
    (T/(k+'.trace')).write_bytes(data[:-1024]+(T/(k+'.png')).read_bytes())
    return scene(k,OUT=T,exram=data[-1024:])
def adapt(tb):
    tb=change(tb,'nes_rom_early service(',"nes_rom_early service(.mz_ext(1'b0),")
    tb=change(tb,'nes_probe core(',"nes_probe core(.mz_ext(1'b0),.mz_small(1'b1),")
    tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
    return tb
def check(root,k):
    if not (root/'x5u').exists():shutil.copytree(OUT/'trial01/x5u',root/'x5u')
    if not (root/(k+'-pins.txt')).exists():
        run(k,OUT=root,GAMES={k:('x5u',0x7cc9c669)},CARTS={'x5u':CARTS['m5g']},seed=seed,rom=lambda _:rom('castle'),buttons=128,adapt=adapt,exrom=True,pins_only=k not in ('a','b'))
    replay(root,k,0)
    print('PASS',k,flush=True)
if __name__=='__main__':
    for k in sys.argv[2:]:check(T/sys.argv[1],k)
