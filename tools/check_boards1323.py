# SPDX-License-Identifier: MIT
"""Both linked ARM images, legacy resolution and EEPROM/slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1323 import BASE,OUT,NAME,REPO,TREE,SMALL,LARGE,PROBES
from play_boards1323 import GAMES,CARTS,rom,wide
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-b159.bi3','nes-b159x.bi3'}


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1323').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    z=rom('z1').read_bytes()
    explicit=z[:6]+bytes.fromhex('f298000010')+z[11:]
    for key,raw in [('knight',rom('knight').read_bytes()),('z1',z),('explicit',explicit)]:
        legacy=key=='z1'
        before=0xaa if legacy else 0xa9
        initial='/sd2snes/nes-b16e.bi3' if legacy else IMAGE
        for mode in ('debug','release'):
            select(arm,mode,raw,before,initial)
        args=dict(raw=raw,image=IMAGE)
        d=run(0xa9,arm,1,**args,slot_replies=[bytes([0xa9,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(0xa9,arm,1,**args,wrong_band_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,before,reentry=False,resolved=0xa9,
                         initial_image=initial.encode(),image=IMAGE.encode())==IMAGE.encode()
        d['debug_first_data']=debug_first_data(arm,raw,0xa9,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    assert not debug_crc(z[:-1]+bytes([z[-1]^1]),arm,0xaa)
    other='/sd2snes/nes-b16e.bi3'
    z3=wide.rom('z3').read_bytes()
    assert debug_crc(z3,arm,0xaa,reentry=False,resolved=0xaa,
                     initial_image=other.encode(),image=other.encode())==other.encode()
    report['z3']=run(0xaa,arm,1,raw=z3,image=other)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1322.json').read_bytes())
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
        old=SMALL if key=='knight' else LARGE
        data=(old.parents[1]/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(0xa9,crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=True,battery_bytes=128,gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',legacy_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=128)
        print('PASS',key,'EEPROM, slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm)
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
