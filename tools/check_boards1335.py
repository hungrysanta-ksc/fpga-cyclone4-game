# SPDX-License-Identifier: MIT
"""Both linked ARM images, MMC3 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1335 import BASE,OUT,NAME,REPO,TREE,PROBES,VERTICAL
from play_boards1335 import GAMES,CARTS,rom,SAVE
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import Machine,fat16,run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m4sh.bi3','nes-m4vt.bi3'}


def headers(arm,mode):
    from check_surom1085 import classify
    cpu=Machine(arm/mode/'link/src',fat16())
    previous=Machine(BASE/mode/'link/src',fat16())
    for k in ('cup','sol'):
        raw=rom(k).read_bytes()
        for delta in (-1,1):assert not classify(cpu,raw[:16],len(raw)+delta)
        for fmt in (0,8):
            for flags in range(16):
                h=bytearray(raw[:6]+bytes([64+flags,fmt])+bytes(8))
                if fmt:h[10]=0x70 if flags&2 else 7
                n=len(raw)+512*bool(flags&4)
                # Preserve the existing 128K horizontal trainer path.
                expected=0x89 if flags in (1,3) else 0x96 if k=='sol' and flags in (0,2,4,6) else 0
                board=classify(cpu,h,n)
                assert board==classify(previous,h,n)==expected,(k,fmt,flags)
                if fmt:
                    h[10]=7 if flags&2 else 0x70
                    assert not classify(cpu,h,n)
        # NES 2.0 exponent encoding must follow the decoded byte count.
        bits=CARTS[GAMES[k][0]][1]
        ext=bytearray(raw[:16])
        ext[4]=ext[5]=bits<<2
        ext[7]=8
        ext[9]=255
        ext[10]=0x70 if raw[6]&2 else 7
        assert classify(cpu,ext,len(raw))==0x89
        ext[6]&=~1
        assert (classify(cpu,ext,len(raw))==0x96)==(k=='sol')
        h=bytearray(raw[:16])
        h[5]=8 if k=='sol' else 16
        assert classify(cpu,h,16+h[4]*16384+h[5]*8192)!=0x89
    return 106


def variants(arm):
    cases=0
    for key in GAMES:
        h=bytearray(rom(key).read_bytes()[:16])
        board=CARTS[GAMES[key][0]][0]
        raw=bytes(h)+bytes([len(key)])+bytes(range(1,256))+bytes(range(256))*(h[4]*64+h[5]*32-1)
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
    groups={0xc8:(0xa6,),0xc7:(0xa2,0xb2),0xba:(0xab,0xac),0xbc:(0x9f,0xa0),0xbf:(0x97,0x98,0x9e),
            0xc0:(0xa9,),0xc1:(0xa8,),0xc2:(0xb1,0xb3),0xc4:(0xb0,0x9d,0xad),0xc5:(0x94,0xae)}
    for i in range(256):
        got=table[i-0x94] if 0x94<=i<=0xb3 else 0
        assert (got or i)==next((k for k,v in groups.items() if i in v),i)
    return 256


def check(arm,*,edition=1335,baseline=BASE,replaces=True):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert ((f'nes-{tag}-debug{edition}').encode() in fw)==(mode=='debug')
        report[mode]=dict(table_cases=initial_ids(arm/mode/'link/src'),flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,baseline))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(baseline,mode,raw,chip,'/sd2snes/nes-'+('m4sh' if chip==0x96 else 'm4vt')+'.bi3' if replaces else IMAGE)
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


def saves(arm,core,*,baseline=BASE):
    report={}
    for key in (*SAVE,'sol'):
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        battery=bool(raw[6]&2)
        source=VERTICAL.parent.parent if key=='sol' else core
        data=(source/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        if key=='sol':
            prior=json.loads((REPO/'analysis/nes-boards1331.json').read_bytes())
            assert battery and hashlib.sha256(data).hexdigest()==prior['saves'][key]['payload_sha256']
        for mode in ('debug','release'):
            for src,dst in ((baseline,arm),(arm,baseline)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=battery,gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',payload_sha256=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=8192 if battery else 0)
        print('PASS',key,'slot, battery',battery,flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='headers':
            result={mode:headers(arm,mode) for mode in ('debug','release')}
            (arm/'headers.json').write_text(json.dumps(result))
            print(result)
        elif action=='check':check(arm)
        elif action=='saves':saves(arm,core)
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
