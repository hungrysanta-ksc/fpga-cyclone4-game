"""Compare the old and new capture engines against one unchanged PPU timeline."""
from prepare_cart1106 import GAMES,OUT,PRIOR,rom,ROOT,scene,CARTS,run as gameplay
from play_cart1102 import capture
from loader_cart1102 import run,TESTS
from probe_surom1085 import run_script
from collections import Counter
import json,sys

EXTRA={'joe-start':('joe',600),'chip2-title':('chip2',300),'joe-stage':('joe',1500)}

def samples(simulate):
    for name,(key,frame) in EXTRA.items():
        if simulate:
            gameplay(name,OUT=OUT,GAMES={name:GAMES[key]},CARTS=CARTS,seed=scene,
                     rom=lambda _:rom(key),pins_only=True)
        else:
            capture(name,frame,OUT=OUT,rom=lambda _:rom(key))

def survey():
    dst=OUT/'masks'
    dst.mkdir(exist_ok=True)
    for key in ('joe','chip2','banana'):
        lines=run_script(key,rom(key),'mask1106',dst).splitlines()
        freq=Counter(int(l.split()[3]) for l in lines if not l.startswith(b'P '))
        print(key,dict(freq),flush=True)

def compare(key,clip=False):
    result={}
    for version,path in ((1105,PRIOR),(1106,OUT)):
        name=f'replay-{version}-{key}'+('-clip' if clip else '')
        tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@',str(int(clip)))
        log=run(name,path/GAMES[key.split('-')[0]][0],'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))
        result[version]=[s[2:] for s in log.splitlines() if s.startswith(('# CAPTURE ','# PASS '))]
        print(name,result[version],flush=True)
    return result

if __name__=='__main__':
    if 'survey' in sys.argv:survey()
    elif 'samples' in sys.argv:samples(False)
    elif 'pins' in sys.argv:samples(True)
    else:
        data={}
        for key in sys.argv[1:] or ['joe','chip2','banana','cat','srw2','uninvited',*EXTRA]:
            if key in EXTRA and not (OUT/(key+'-pins.txt')).exists():
                samples(True)
            data[key]=compare(key)
            if key=='chip2':data['chip2-clip']=compare(key,True)
        (OUT/'raster.json').write_text(json.dumps(data,indent=2))
