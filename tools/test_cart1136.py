"""Run three live NMI seeds, save/STOP/restore and recheck the captured display."""
from play_cart1136 import *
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
    if key=='dqk':
        tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    else:
        tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
        tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
        tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run(prefix+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def exercise(key):
    if key in GAMES:
        name=GAMES[key][0]
        run(key,seed=scene,**ARGS)
        spi.checkpoint(OUT=OUT,CARTS={name:CARTS[name]},cart_name=name,scene=key,words=len(scene(key))//8)
        for tool in ('vlib','vlog','vsim'):
            (OUT/f'checkpoint-{tool}.log').replace(OUT/f'{key}-checkpoint-{tool}.log')
        replay(key,OUT/name,'replay-1136-')
        if key=='hokuto':replay(key,SU/'su','old-')
    elif key=='dqj':
        from shutil import copyfile
        from play_cart1102 import rom as original
        copyfile(OUT.with_name('nes-cart1102')/'dq.trace',OUT/'dqj.trace')
        run(key,seed=scene,pins_only=True,OUT=OUT,CARTS=CARTS,
            GAMES={'dqj':('su',0xa1489f3e)},rom=lambda _:original('dq'))
        replay(key,SU/'su','replay-before-')
        replay(key,OUT/'su','replay-1136-')
    elif key=='regression':
        from shutil import copyfile
        copyfile(UX.with_name('nes-cart1134')/'cocoron-pins.txt',OUT/'cocoron-pins.txt')
        replay('cocoron',OUT/'su','replay-1136-')
    elif key.startswith('replay-'):
        k=key[7:]
        replay(k,OUT/GAMES[k][0],'replay-1136-')
    else:raise ValueError(key)

if __name__=='__main__':
    failures=[]
    for key in sys.argv[1:] or [*GAMES,'regression','dqj']:
        try:exercise(key)
        except Exception:
            failures.append(key)
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
    if failures:raise RuntimeError(failures)
