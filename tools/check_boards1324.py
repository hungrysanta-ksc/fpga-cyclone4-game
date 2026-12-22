# SPDX-License-Identifier: MIT
"""Both linked ARM images, Taito modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1324 import BASE,OUT,NAME,REPO,TREE,SMALL,LARGE,PROBES
from play_boards1324 import GAMES,CARTS,rom
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-t48.bi3','nes-t48x.bi3'}


def variants(arm):
    cases=0
    for mapper in (33,48):
        for vertical in (0,1):
            for ext in (0,8):
                for pages in (16,32):
                    h=b'NES\x1a'+bytes((8,pages,((mapper&15)<<4)|vertical,(mapper&240)|ext))+bytes(8)
                    raw=h+bytes(range(256))*(512+32*pages)
                    assert crc32(raw) not in [crc for _,crc in GAMES.values()]
                    for mode in ('debug','release'):select(arm,mode,raw,0xa8,IMAGE)
                    assert debug_first_data(arm,raw,0xa8,IMAGE)[-1]==0x61
                    assert run(0xa8,arm,1,raw=raw,image=IMAGE)['menu_released']
                    cases+=1
    assert cases==16
    return cases


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1324').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(BASE,mode,raw,0xa8,'/sd2snes/nes-'+board+'.bi3')
            select(arm,mode,raw,0xa8,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(0xa8,arm,1,**args,slot_replies=[bytes([0xa8,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(0xa8,arm,1,**args,wrong_taito_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,0xa8)==1
        d['debug_first_data']=debug_first_data(arm,raw,0xa8,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1323.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def saves(arm):
    report={}
    for key,(name,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        old=SMALL if key=='bubble' else LARGE
        data=(old.parents[1]/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=False,gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',legacy_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=0)
        print('PASS',key,'slot, no EEPROM',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm)
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
