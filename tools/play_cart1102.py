"""Capture a post-start scene from each original, never ship the private data."""
from pathlib import Path
from zlib import crc32
from probe_surom1085 import run_script
from prepare_cart1102 import OUT
GAMES={'cap':('m4-32',0xefe35d6f),'adv':('m4-32',0xa58fe808),'usa':('tf',0x5df3b524),
       'kirby':('chrrom',0x248c7140),'moai':('m3',0x4a958fc4),'dq':('su',0xa1489f3e)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])

def capture(key,frame,*,OUT=OUT,rom=rom,disable_db=False):
    data=run_script(key+'-raw',rom(key),'play1102',OUT,disable_db=disable_db,FRAME=frame,HKROM=str(key=='star').lower(),SU=str(key in ('dq','ikari','simon','chip','lion','tsubasa')).lower(),
                    WORLD1=str(key=='smb3').lower(),BLANK_NMI=str(key in ('banana','star')).lower(),
                    PICK=str(key=='cat').lower(),ADVANCE={'cat':7000,'srw2':3600}.get(key,0))
    print(key,data.split(b'\n',1)[0][:140],flush=True)
    sig=b'\x89PNG\r\n\x1a\n'
    scene,*shots=data.split(sig)
    assert len(shots)>1
    (OUT/(key+'.trace')).write_bytes(scene+sig+shots[0])
    for i,png in enumerate(shots):
        (OUT/(key+(f'-shot{i*150}' if i else '')+'.png')).write_bytes(sig+png)

if __name__=='__main__':
    import sys
    for key in sys.argv[1:] or GAMES:capture(key,{'dq':5000,'cap':9400}.get(key,1350))
