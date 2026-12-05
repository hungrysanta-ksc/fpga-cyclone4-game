"""Drive the shipping MMC3 path from active game NMIs."""
from play_cart1137 import *
from test_cart1102 import run,seed
from test_cart1105 import test
import loader_cart1102 as spi
from shutil import copyfile
import traceback


def display(key,*,OUT=OUT,GAMES=GAMES,edition=1137):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    tb=tb.replace('logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=tb.replace(' task tick;',""" always @(posedge clk) if(dut.fetch_event && dut.fetch_data[49])
   $display("SPR %h",dut.fetch_data);
 task tick;""")
    spi.run(f'replay-{edition}-'+key,OUT/GAMES[key][0],'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))


def scene(key):
    data=seed(key,OUT=OUT)
    assert data[40]&16
    data[20]&=~8
    return data
def playtest(key):
    if key.startswith('base-'):
        from test_cart1115 import display as original
        key=key[5:]
        games={key:GAMES['gun']}
        run(key,seed=scene,pins_only=key!='gun',**dict(ARGS,GAMES=games))
        original(key,OUT=OUT,GAMES=games,edition=1137)
        return
    archived=OUT/'before'
    archived.mkdir(exist_ok=True)
    for suffix in ('-pins.txt','-vsim.log','-gameplay.bin'):
        path=OUT/(key+suffix)
        if path.exists() and not (archived/path.name).exists():copyfile(path,archived/path.name)
    prior=OUT/f'replay-1137-{key}-vsim.log'
    if prior.exists() and not (archived/prior.name).exists():copyfile(prior,archived/prior.name)
    games={key:('paired',GAMES['gun'][1])}
    args=dict(ARGS,GAMES=games,CARTS={'paired':CARTS['m4sv']})
    if key=='gun':
        test(key,OUT=OUT,CARTS=args["CARTS"],GAMES=games,scene=scene,ARGS=args)
    else:
        run(key,seed=scene,pins_only=True,**args)
    display(key,OUT=OUT,GAMES=games,edition=1137)
if __name__=='__main__':
    failed=[]
    for k in sys.argv[1:] or ['base-area','base-gun','base-shop','area','gun','shop']:
        try:playtest(k)
        except Exception:
            (OUT/(k+'-error.log')).write_text(traceback.format_exc())
            failed.append(k)
    if failed:raise ValueError(failed)
