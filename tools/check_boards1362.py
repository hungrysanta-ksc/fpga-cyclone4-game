# SPDX-License-Identifier: MIT
"""Linked selectors, real ARM menu on virtual FAT and bidirectional state compatibility."""
from play_boards1362 import *
from unittest.mock import patch
from check_boards1312 import select,debug_first_data
from check_boards1311 import selectors
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
import check_boards1349 as old
import check_boards1356 as volume
from package_boards1311 import image
from zipfile import ZipFile
from zlib import crc32
import hashlib,json,struct

RETIRED={'nes-vrc7b.bi3','nes-v4r.bi3'}
IMAGE='/sd2snes/'+NAME
PREV=json.loads((REPO/'analysis/nes-boards1361.json').read_bytes())
TARGET=(set(PREV['installed_images'])-RETIRED)|{NAME}

def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        length,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and length+512==len(fw)<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1362').encode() in fw)==(mode=='debug')
        d=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        d['routes']=routes(arm,mode,TARGET,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
        assert d['ids']==PREV['arm'][mode]['ids']
        print(mode,d['flash'],d['routes'],flush=True)
        report[mode]=d
    with ZipFile(PRIOR/'handoff'/PREV['archives']['release']['zip']) as z:
        files=(set(json.loads(z.read('manifest.json'))['files'])-RETIRED)|{NAME}
    report['files']=sorted(files)
    for k,(name,crc) in GAMES.items():
        raw=rom(k).read_bytes()
        assert crc32(raw)==crc
        chip=CARTS[name][0]
        for mode in ('debug','release'):
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+('vrc7b' if chip==0xb4 else 'v4r')+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,installed=files,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        assert d['menu_released']
        assert run(chip,arm,1,**args,installed=(files|RETIRED)-{NAME})['rejected_before_start']
        for phase in ('initial','bound'):d[phase]=run(chip,arm,1,**args,wrong_vrc_id=phase)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[k]=d
        print('PASS',k,flush=True)
    report['variants']=old.variants(arm)
    for ext in (0,8):
        for work in (0,1):
            h=bytearray(b'NES\x1a'+bytes((16,32,80,80|ext))+bytes(8))
            if ext:h[8],h[10]=16,7*work
            else:h[8]=work
            raw=bytes(h)+bytes(range(256))*2048
            assert crc32(raw)!=GAMES['tiny2'][1]
            for mode in ('debug','release'):select(arm,mode,raw,0xb4,IMAGE)
            assert debug_first_data(arm,raw,0xb4,IMAGE)[-1]==0x61
            assert run(0xb4,arm,1,raw=raw,image=IMAGE)['menu_released']
            report['variants']+=1
    (arm/'checks.json').write_text(json.dumps(report,indent=2))

def verify(arm,root,job):
    with patch.multiple(old,BASE=BASE,IMAGE=IMAGE,TREE=TREE,SAVE=SAVE,GAMES=GAMES,CARTS=CARTS,rom=rom):
        if job=='check':check(arm)
        elif job=='geometry':
            old.geometry(arm,bandai=True,extra={0xb8:68,0xb9:64,0xaa:72,0x83:64,0xa1:68,0x7c:80,0x8b:84,0x99:88,0xb4:80})
        elif job=='recent':
            from recent_boards1332 import test
            recent={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(recent,indent=2))
        elif job=='saves':
            for game in ('crisis','tiny','paro'):
                f=SAMPLES[game]+'-gameplay.bin'
                shutil.copyfile(four.OUT/'trial01'/f,root/f)
            old.saves(arm,root)
        elif job=='reselect':
            with patch.multiple(volume,IMAGE=IMAGE,SAMPLES=['tiny2',*four.GAMES],GAMES=GAMES,CARTS=CARTS,rom=rom):
                volume.reselect(arm)
        elif job=='menu':old.menu(root,[TREE],settle=True,client_root=PROBES)
        elif job=='image':print(image(arm,root,tree=TREE,filename=NAME))
        else:raise ValueError(job)

if __name__=='__main__':
    for job in sys.argv[3:]:verify(OUT/sys.argv[1],OUT/sys.argv[2],job)
