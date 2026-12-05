"""Run both live NMI seeds, save/STOP/restore and recheck the captured display."""
from play_cart1134 import *
from test_cart1102 import seed
from test_cart1105 import test
import loader_cart1102 as spi
import traceback

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def replay(key,board,prefix):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run(prefix+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def exercise(key):
    if key in GAMES:
        name=GAMES[key][0]
        test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
        replay(key,OUT/name,'replay-1134-')
    elif key=='regression':
        from shutil import copyfile
        for game in ('air','contra','duck'):
            copyfile(UX/(game+'-pins.txt'),OUT/(game+'-pins.txt'))
            replay(game,OUT/'unh','replay-1134-')
    elif key=='intro':
        from shutil import copyfile
        base=PRIOR/'nes5/nes-cart1129'
        for folder,ext in [('','-pins.txt'),('','.trace'),('following','.trace'),('following','.png')]:
            copyfile(base/folder/('contra'+ext),OUT/folder/('intro'+ext))
        replay(key,UX/'unh','old-')
        replay(key,OUT/'unh','replay-1134-')
    elif key in ('loader','registers'):
        import matrix_cart1129 as ux
        ux.OUT=OUT
        if key=='loader':spi.loader('unh',OUT=OUT,CARTS=CARTS,adapt=ux.loader_tb)
        else:ux.registers('unh')
    elif key.startswith('replay-'):
        k=key[7:]
        replay(k,OUT/GAMES[k][0],'replay-1134-')
    else:raise ValueError(key)

if __name__=='__main__':
    failures=[]
    for key in sys.argv[1:] or ['twin','cocoron','intro','registers','loader','regression']:
        try:exercise(key)
        except Exception:
            failures.append(key)
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
    if failures:raise RuntimeError(failures)
