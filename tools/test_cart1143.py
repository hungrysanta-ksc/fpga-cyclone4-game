from play_cart1143 import *
from test_cart1102 import run,seed
from test_cart1115 import display
from test_cart1105 import test
import traceback,shutil,struct,sys
import loader_cart1102 as spi
def replay(key,change=False):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    prefix='replay-fixed'
    if change:
        # The 33rd column is fetched even if outside the visible left-aligned
        # viewport. A changed attribute there must break exact identity.
        prefix='replay-negative'
        tb=tb.replace('scroll_access}=v;',"""scroll_access}=v;
   if(scanline>=230 && dot>=242 && dot<=248)bg_attribute[0]=!bg_attribute[0];""")
    log=spi.run(prefix+'-'+key,OUT/'fixed/b16e','replay1106',tb,
        'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
        OUT=OUT,pins=OUT/(key+'-pins.txt'))
    print(next(x for x in log.splitlines() if x.startswith('# CAPTURE')),flush=True)
    if change:assert 'valid=0 errors=0000800' in log
    else:assert 'valid=1 errors=0000000 patcherr=00' in log

def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert row[13]==0
    banks=sum(v<<(8*i) for i,v in enumerate(row[-8:]))
    control=(row[12]<<16)|(row[11]<<24)|(1<<59)
    struct.pack_into('<QQQ',state,33*8,banks,control,row[14]|(row[10]<<4))
    state[20]&=~8
    return state
def trial(key,full=False):
    games={key:GAMES['z3']}
    args=dict(OUT=OUT,CARTS=CARTS,GAMES=games,rom=lambda _:rom('z3'))
    if full:test(key,OUT=OUT,CARTS=CARTS,GAMES=games,scene=scene,ARGS=args)
    elif not (OUT/(key+'-pins.txt')).exists():run(key,seed=scene,pins_only=True,**args)
    display(key,OUT=OUT,GAMES=games,edition=1143)
if __name__=='__main__':
    failed=[]
    baseline=['f'+str(n) for n in frames]
    for k in sys.argv[1:] or baseline+['='+k for k in baseline if k!='f2700']+['guard','save']:
        try:
            if k.startswith('='):replay(k[1:])
            elif k=='guard':replay('f1800',True)
            elif k in ('save','spi'):
                copytree(PRIOR/'b159x',OUT/'b159x',dirs_exist_ok=True)
                shutil.copyfile(OUT/'f1800.trace',OUT/'slot.trace')
                if k=='save':trial('slot',True)
                else:
                    assert 'PASS SAVE STOP cold LOAD' in (OUT/'slot-vsim.log').read_text(errors='replace')
                    spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name='b16e',scene='slot')
                    for tool in ('vlib','vlog','vsim'):
                        (OUT/f'checkpoint-{tool}.log').replace(OUT/f'slot-checkpoint-{tool}.log')
                assert (OUT/'slot-pins.txt').read_bytes()==(OUT/'f1800-pins.txt').read_bytes()
            else:trial(k)

        except Exception:
            (OUT/(k+'-error.log')).write_text(traceback.format_exc())
            failed.append(k)
    if failed:raise RuntimeError(failed)
