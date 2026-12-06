"""Replay the 128 KiB VRC4b board with CPU A1/A0 register selection."""
from play_cart1149 import *
from test_cart1148 import scene,trial,registers,spi,traceback
from verify_cart1149 import SAMPLES,SAVE

args=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES)
scene=partial(scene,**args)
trial=partial(trial,**args,rom=rom,pad=pad,scene=scene,edition=1149)
registers=partial(registers,OUT=OUT,short=True,a0=2,a1=1)

def replay():
    from test_cart1115 import display
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    def check(name,board,body):
        return spi.run(name,board,'replay1106',body,files,OUT=OUT,pins=OUT/'gradius18-pins.txt')
    before=check('prior-gradius18',PRIOR/'v23s',tb)
    assert 'valid=0 errors=0000000 patcherr=08' in before
    for i in SAMPLES['gradius']:
        key='gradius'+str(i)
        display(key,OUT=OUT,GAMES={key:GAMES['gradius']},edition=1149)
    # The last pixel of the left eight must still force raw storage.
    guard=tb.replace('dot=x;color=rgb;', "dot=x;color=rgb ^ ((y==222 && x==9)?6'd1:6'd0);")
    assert guard!=tb
    after=check('edge-gradius18',OUT/'vrc4b',guard)
    assert 'PATCH y=214 mask=0e' in after and 'valid=1 errors=0000000 patcherr=00' in after

if __name__=='__main__':
    failed=[]
    samples=[("" if i==SAVE[g] else "+")+g+str(i) for g in GAMES for i in SAMPLES[g]]
    for key in sys.argv[1:] or ["registers",*CARTS,*samples,"replay"]:
        try:
            if key=='registers':
                for name in CARTS:registers(name)
            elif key=='replay':replay()
            elif key in CARTS:spi.loader(key,OUT=OUT,CARTS=CARTS)
            else:trial(key.lstrip('+'),not key.startswith('+'))
        except Exception:
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
            failed.append(key)
    if failed:raise RuntimeError(failed)
