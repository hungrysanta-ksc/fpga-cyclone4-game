# SPDX-License-Identifier: MIT
"""Both linked ARM images, MMC1 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1329 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1329 import GAMES,CARTS,rom,SCENES,OLD
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import Machine,fat16,run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-s1rom.bi3','nes-ser32.bi3'}


def variants(arm):
    cases=0
    for key in GAMES:
        h=bytearray(rom(key).read_bytes()[:16])
        board=CARTS[GAMES[key][0]][0]
        raw=bytes(h)+bytes(range(256))*(h[4]*64+h[5]*32)
        assert crc32(raw) not in [crc for _,crc in GAMES.values()]
        for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
        assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
        assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
        cases+=1
    assert cases==7
    return cases


def initial_ids(src):
    m=Machine(src,fat16())
    addr,=[v for k,v in m.sym.items() if k.startswith('family.')]
    table=m.u.mem_read(addr,32)
    groups={0xba:(0xab,0xac),0xbc:(0x9f,0xa0),0xbf:(0x97,0x98,0x9e),
            0xc0:(0xa9,),0xc1:(0xa8,),0xc2:(0xb1,0xb3),0xc4:(0xb0,0x9d,0xad),0xc5:(0x94,0xae)}
    for i in range(256):
        got=table[i-0x94] if 0x94<=i<=0xb3 else 0
        assert (got or i)==next((k for k,v in groups.items() if i in v),i)
    return 256


def check(arm,*,edition=1329,baseline=BASE,replaces=True):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert ((f'nes-{tag}-debug{edition}').encode() in fw)==(mode=='debug')
        report[mode]=dict(initial_ids=initial_ids(arm/mode/'link/src'),flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,baseline))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(baseline,mode,raw,chip,'/sd2snes/nes-'+board+'.bi3' if replaces else IMAGE)
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_latch_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/f'analysis/nes-boards{edition-1}.json').read_bytes())
    retired=RETIRED if replaces else set()
    images=(set(prior['installed_images'])-retired)|{NAME}
    paths={m:routes(arm,m,images,baseline=baseline,replacements={'/sd2snes/'+k:IMAGE for k in retired})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def saves(arm,*,baseline=BASE):
    report={}
    for scene,key in SCENES.items():
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        battery=bool(raw[6]&2)
        data=(OLD[scene]/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((baseline,arm),(arm,baseline)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=battery,gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',legacy_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=8192 if battery else 0)
        print('PASS',key,'slot, battery',battery,flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm)
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
