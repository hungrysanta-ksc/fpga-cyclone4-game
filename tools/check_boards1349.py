# SPDX-License-Identifier: MIT
"""Both linked ARM images, VRC4 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1349 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1349 import GAMES,CARTS,rom,SAVE
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-v4u.bi3','nes-v4l.bi3'}


def geometry(arm,*,extra=None,bandai=False):
    """Check the shared BEGIN computation in both ELFs against the legacy modes."""
    from check_boards1311 import Machine, fat16
    sizes={0x8e:0xa0000,0x89:0x20000,0xa9:0x60000,0x90:0x80000,0x92:0x20000}
    fixed={0x88:72,0x7c:64,0x8b:68,0x9c:68,0xb7:64,0xaf:128,0x82:128,0xad:80,0x96:72,0x9b:72,0x9e:68,0x9f:64,0xa0:68,0xab:64,0xac:68}
    fixed.update(dict.fromkeys((0x85,0xb5,0x7f,0x86,0xa6,0xb2,0xb1,0xae),68))
    fixed.update(dict.fromkeys((0x8f,0x84,0x7e,0x80,0x93,0xa2,0xb3,0x94),64))
    fixed.update({0xb1:76,0xb3:72})
    fixed.update(extra or {})
    def vectors(i):
        if i in sizes:
            for n in ((0x60000,0x80000) if i==0xa9 and bandai else (sizes[i],sizes[i]//2)):
                if i in (0x90,0x92):
                    yield n+0x20000,n,0,0,0,4 if n==sizes[i] else 0
                else:
                    yield n,0,0,0,0,(68 if n==sizes[i] else 64)+(16 if i==0xa9 and bandai else 0)
        elif i in (0x97,0x98):
            for v in (0,1):yield 0,0,v,0,0,64+8*(i==0x97)+16*v
        elif i in (0x81,0xa7):
            for p in (16384,32768):
                for c in (1,2,4):
                    for v in (0,1):
                        for direct in (0,1):
                            cn=(c-1)*32+16*direct if i==0x81 else 0
                            yield p+c*8192,p,v,direct,0,cn+4*(p==16384)+8*v
        elif i in (0xa8,0xa4,0x9d,0xb0):
            for n in (0x20000,0x40000):
                for config in (0,4,8,12,32,64):
                    yield n,n,0,0,config,config | ((80 if n==0x40000 else 64) if i==0xa8 else 0)
        else:yield 0,0,0,0,0,fixed.get(i,0)
    result={}
    for mode in ('debug','release'):
        m=Machine(arm/mode/'link/src',fat16())
        count=0
        for i in range(256):
            for total,prg,v,direct,config,expected in vectors(i):
                for sym,value in zip(('board_id','cart_bytes','prg_bytes','nr_vertical','cn_direct','ux_config'),
                                     (i,total,prg,v,direct,config)):
                    m.u.mem_write(m.sym['nes_'+sym],value.to_bytes(4 if sym.endswith('_bytes') else 1,'little'))
                got=m.call('nes_begin_geometry')
                assert got==expected,(mode,i,total,got,expected)
                count+=1
        result[mode]=count
    (arm/'geometry.json').write_text(json.dumps(result))


def variants(arm):
    cases=0
    for mapper,sub,board,n in ((23,2,0xb2,16),(25,2,0xa2,16),(23,2,0xb1,8),(25,1,0xb3,8)):
        for ext in (0,8):
            for work in (0,1):
                h=bytearray(b'NES\x1a'+bytes((n,n*2,(mapper&15)<<4,(mapper&240)|ext))+bytes(8))
                if ext:h[8],h[10]=sub<<4,7*work
                else:h[8]=work
                raw=bytes(h)+bytes(range(256))*(128*n)
                assert crc32(raw) not in [crc for _,crc in GAMES.values()]
                for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
                assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
                assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
                cases+=1
    assert cases==16
    return cases


def check(arm,*,edition=1349,baseline=BASE,retired=RETIRED):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug'+str(edition)).encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,baseline))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(baseline,mode,raw,chip,('/sd2snes/nes-'+('v4u' if chip in (0xb1,0xb3) else 'v4l')+'.bi3') if retired else IMAGE)
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_vrc_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/f'analysis/nes-boards{edition-1}.json').read_bytes())
    images=(set(prior['installed_images'])-retired)|{NAME}
    paths={m:routes(arm,m,images,baseline=baseline,replacements={'/sd2snes/'+k:IMAGE for k in retired})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def saves(arm,core):
    report={}
    for key in GAMES:
        scene=key+str(SAVE[key])
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        data=(core/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        other=(0xa2,0x80000) if len(raw)==0x40010 else (0xb1,0x40000)
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert len(raw)==16+(1<<CARTS[name][1])+(1<<CARTS[name][2])
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),src,8192,mode,
                             has_battery=bool(raw[6]&2),gameplay=data,restore_root=dst,other_cart=other)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,wrong_geometry_rejected=True,battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm,core)
        elif action=='geometry':geometry(arm)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
