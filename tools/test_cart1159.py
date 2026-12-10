"""Run three live NMI seeds, save/STOP/restore and recheck the captured display."""
from play_cart1159 import OUT,CARTS,GAMES,rom,pad,sys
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
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run(prefix+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def exercise(i):
    key='jesus'+str(i)
    run(key,seed=scene,OUT=OUT,CARTS=CARTS,GAMES={key:GAMES['jesus']},rom=lambda _:rom('jesus'),
        buttons=pad('jesus',60*i),pins_only=i!=90)
    replay(key,OUT/'su','replay-1159-')
    if i==90:
        spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name='su',scene=key,words=len(scene(key))//8)

if __name__=='__main__':
    for i in map(int,sys.argv[1:] or [90,12,1]):
        try:exercise(i)
        except Exception:
            (OUT/f'error{i}.log').write_text(traceback.format_exc())
            raise
