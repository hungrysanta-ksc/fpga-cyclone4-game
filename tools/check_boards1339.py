# SPDX-License-Identifier: MIT
"""Both linked ARM images, SH2 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1339 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1339 import GAMES,CARTS,rom,SCENES
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m165.bi3','nes-m165x.bi3'}


def variants(arm):
    cases=0
    for key in GAMES:
        h=rom(key).read_bytes()[:16]
        raw=h+bytes(range(256))*(h[4]*64+h[5]*32)
        if len(raw)==0xc0010:raw=raw[:0xba010]+bytes(0x6000)
        assert crc32(raw) not in [crc for _,crc in GAMES.values()]
        board=CARTS[GAMES[key][0]][0]
        for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
        assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
        assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
        cases+=1
    return dict(accepted=cases)


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1339').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+board+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_sh_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        if board=='m165x':
            bad=raw[:-1]+bytes([raw[-1]^1])
            run(chip,arm,1,raw=bad,image=IMAGE,reject_crc=True)
            assert debug_crc(bad,arm,chip,rejected_offset=0xbff00)==0
            d['nonuniform_tail_rejected']=True
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1338.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def saves(arm,core):
    report={}
    for scene,key in SCENES.items():
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        data=(core/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==17168 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert raw[6]&2 and len(raw)==16+(1<<CARTS[name][1])+(1<<CARTS[name][2])
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),src,8192,mode,
                             has_battery=bool(raw[6]&2),gameplay=data,restore_root=dst)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm,core)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],client_root=PROBES)
        else:raise ValueError(action)
