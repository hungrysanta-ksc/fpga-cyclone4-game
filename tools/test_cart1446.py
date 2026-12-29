# SPDX-License-Identifier: MIT
"""1446. Run via the project FLOAT wrapper only."""
import sys,shutil,struct,traceback
from pathlib import Path
from unittest.mock import patch
from zlib import crc32
import test_cart1102 as play
import test_cart1445 as retro
import scene_cart1445 as scene
from prepare_cart1446 import OUT,GAMES,rom

def slot(k,side):
    raw=rom(k).read_bytes()
    f=next((Path.home()/'Downloads').glob(f'{crc32(raw):08x}-*-1{side}-*.nsv'))
    data=f.read_bytes()
    body=data[36:]
    magic,ver,crc,n,idx,size,seq,payload,h=struct.unpack_from('<4s8I',data)
    assert (magic,ver,crc,n,idx,size,payload,h)==(b'NESS',1,crc32(raw),len(raw)-16,1,GAMES[k][2]*8,crc32(body),crc32(data[:32]))
    assert len(body)==size
    return seq,body

def pins(k,name,state,source,buttons=0):
    root=OUT/'captures'/name
    shutil.copytree(source,root/k,dirs_exist_ok=True)
    (root/(k+'-gameplay.bin')).write_bytes(state)
    def shorter(key,**opts):
        opts.update(pins_only=True,buttons=buttons)
        return original_run(key,**opts)
    original_run=play.run
    with patch.object(scene,'working',lambda _:root),patch.object(scene,'snapshot',lambda _:state),patch.object(play,'run',shorter):
        scene.scene(k,'play')
    capture(k,name)
def capture(k,name):
    with patch.object(retro,'folder',lambda _: OUT/'captures'/name):
        retro.display(k)

def run(case):
    if case=='wait':
        from wait_jbr1446 import test_delay
        test_delay(OUT/'jbr/jbr')
    elif case.startswith('slot-'):
        _,k,side=case.split('-')
        seq,state=slot(k,side)
        print('slot',k,seq,len(state),flush=True)
        pins(k,k+side,state,OUT/k/k,16 if k=='jbr' else 0)
    elif case.startswith('audio-'):
        import audio_cart1446
        audio_cart1446.check(case.split('-')[1])
    elif case.startswith('capture-'):
        _,k,name=case.split('-')
        capture(k,name)
    elif case.startswith('intro-'):
        _,k,name=case.split('-')
        source=OUT/k/k
        pins(k,name,(OUT/'intro'/(name+'.bin')).read_bytes(),source,128 if k=='jbr' else 0)
    else:raise ValueError(case)
if __name__=='__main__':
    failed=[]
    for case in sys.argv[1:]:
        print('BEGIN',case,flush=True)
        try:
            run(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(case)
    if failed:raise SystemExit(str(failed))
