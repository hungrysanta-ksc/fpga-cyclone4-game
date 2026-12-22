# SPDX-License-Identifier: MIT
"""Validate the two linked images and both directions of pre-merge saves."""
import sys,struct,json,hashlib
from unittest.mock import patch
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1365 import BASE,OUT,REPO,PRIOR,NAME,TREE,PROBES
from check_surom1085 import run,debug_crc,state
from check_boards1312 import select,debug_first_data
from check_boards1311 import selectors
from check_boards1317 import routes
from package_boards1311 import image
from check_cart1102 import menu
from test_boards1365 import mm,GAMES,CARTS,CASES,rom
import check_boards1356 as volume
import check_boards1362 as common

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m4u.bi3','nes-nr0.bi3'}
PREV=json.loads((REPO/'analysis/nes-boards1364.json').read_bytes())
TARGET=(set(PREV['installed_images'])-RETIRED)|{NAME}
SCENES={k:mm.game(k) for k in CASES}
SAMPLES=['galaga','dec','arma','wood','joe','gun']

def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        length,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and length+512==len(fw)<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1365').encode() in fw)==(mode=='debug')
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
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+('m4u' if k in mm.GAMES else 'nr0')+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,installed=files,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        assert d['menu_released']
        assert run(chip,arm,1,**args,installed=(files|RETIRED)-{NAME})['rejected_before_start']
        for phase in ('initial','bound'):
            wrong={'wrong_mt_id':phase}
            d[phase]=run(chip,arm,1,**args,**wrong)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[k]=d
        print('PASS',k,flush=True)
    # Unregistered PRG sizes and both mirroring modes. Exercise the linked
    # classifier and fast loader, including the legacy mirroring override.
    for pages in (1,2):
        for vert in (0,1):
            raw=b'NES'+bytes([26,pages,1,vert])+bytes(9)+bytes(16384*pages+8192)
            for mode in ('debug','release'):
                select(arm,mode,raw,0xa7,IMAGE)
            run(0xa7,arm,1,raw=raw,image=IMAGE,installed=files)
            debug_first_data(arm,raw,0xa7,IMAGE)
    report['variants']=4
    (arm/'checks.json').write_text(json.dumps(report,indent=2))

def originals(arm):
    import package_boards1322 as legacy
    with patch.object(legacy,'BASE',BASE),patch.object(legacy,'GAMES',mm.GAMES):
        legacy.saves(arm)
    (arm/'slot-checks.json').replace(arm/'old-slots.json')

def saves(arm,root):
    report={}
    for scene,k in SCENES.items():
        name,crc=GAMES[k]
        raw=rom(k).read_bytes()
        data=(root/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,check_lengths=True,other_cart=(0x9f,len(raw)-16),
                             has_battery=bool(raw[6]&2),gameplay=data)==data
        report[k]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                       bidirectional=True,truncated_rejected=True,wrong_payload_size_rejected=True,battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',k,'slot',flush=True)
    (arm/'gameplay-slots.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    arm,root=[OUT/x for x in sys.argv[1:3]]
    for job in sys.argv[3:]:
        if job=='check':check(arm)
        elif job=='originals':originals(arm)
        elif job=='saves':saves(arm,root)
        elif job=='reselect':
            with patch.multiple(volume,IMAGE=IMAGE,SAMPLES=SAMPLES,GAMES=GAMES,CARTS=CARTS,rom=rom):
                volume.reselect(arm)
        elif job=='menu':menu(root,[TREE],settle=True,client_root=PROBES)
        elif job=='image':print(image(arm,root,tree=TREE,filename=NAME))
        elif job in ('geometry','recent'):common.verify(arm,root,job)
        else:raise ValueError(job)
