# SPDX-License-Identifier: MIT
"""One virtual FAT volume with both mapper families and their original slot IDs."""
from play_boards1361 import *
from unittest.mock import patch
import check_boards1356 as prev
from package_boards1311 import image
from cross_boards1356 import SAMPLES
from check_boards1311 import selectors
from check_boards1317 import routes
from check_boards1312 import select,debug_first_data
from check_surom1085 import run,debug_crc
from zlib import crc32
import hashlib,json,struct

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-mcu.bi3','nes-hkrom.bi3'}
TARGET=(set(json.loads((REPO/'analysis/nes-boards1360.json').read_bytes())['installed_images'])-RETIRED)|{NAME}
KEYS=['star',*SAMPLES]

def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1361').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        report[mode]['routes']=routes(arm,mode,TARGET,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
        print(mode,len(fw),report[mode]['routes'],flush=True)
    for attr in ('ids','routes'):assert report['debug'][attr]==report['release'][attr]
    for key in KEYS+[k for k in ALL if k not in KEYS]:
        name,crc=ALL[key]
        raw=rom(key).read_bytes()
        assert crc32(raw)==crc
        chip=CARTS[name][0]
        old='hkrom' if key=='star' else 'mcu'
        for mode in ('debug','release'):
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+old+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,**{('wrong_latch_id' if chip in (0x89,0x96) else 'wrong_mu_id'):stage})
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))

def verify(arm,root,task):
    with patch.multiple(prev,BASE=BASE,IMAGE=IMAGE,TREE=TREE,SAMPLES=KEYS,GAMES=ALL,CARTS=CARTS,rom=rom):
        if task=='check':check(arm)
        elif task=='reselect':prev.reselect(arm)
        elif task=='saves':
            for k in SAMPLES:shutil.copyfile(PROBES/'nes-window1356/trial01'/(k+'-gameplay.bin'),root/(k+'-gameplay.bin'))
            prev.saves(arm,root)
        elif task=='menu':prev.menu(root,[TREE],settle=True,client_root=PROBES)
        elif task=='image':print(image(arm,root,tree=TREE,filename=NAME))
        else:raise ValueError(task)

if __name__=='__main__':
    for task in sys.argv[3:]:verify(OUT/sys.argv[1],OUT/sys.argv[2],task)
