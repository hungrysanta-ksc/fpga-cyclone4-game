# SPDX-License-Identifier: MIT
"""Both linked ARM images, MMC5 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1351 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_cart1160 import RAM,rom
from check_boards1349 import geometry
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m5p.bi3','nes-m5g.bi3'}


def check(arm,*,edition=1351,baseline=BASE,retired=RETIRED):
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
    for key,chip in [('gaiden',0xb8),('z2',0xb9)]:
        raw=rom(key).read_bytes()
        assert raw[10]==(0x70 if chip==0xb8 else 0x80)
        for mode in ('debug','release'):
            select(baseline,mode,raw,chip,('/sd2snes/nes-'+('m5p' if chip==0xb9 else 'm5g')+'.bi3') if retired else IMAGE)
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_mw_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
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
    for key,chip in [('gaiden',0xb8),('z2',0xb9)]:
        scene=key+'30'
        raw=rom(key).read_bytes()
        crc=crc32(raw)
        data=(PROBES/'nes-cart1160'/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==33505*8+RAM[key]
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(chip,crc,len(raw)-16,len(data),src,RAM[key],mode,has_battery=True,
                             gameplay=data,restore_root=dst,check_lengths=True,other_cart=(chip^1,len(raw)-16))==data
                print('PASS',key,mode,src.name,dst.name,flush=True)
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,wrong_ram_size_rejected=True,rejected_short_by=[1,8192],battery_bytes=RAM[key],payload=len(data))
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


def display(arm,core):
    from compare_cart120 import render
    from consumer_galaga1310 import run as consume
    from wire_galaga1304 import Machine,palette,blocks
    from plan_cart1106 import fields
    from prepare_boards1351 import SMALL,LARGE
    source=PROBES/'nes-cart1160'
    report={}
    for key,chip,old in [('gaiden30',0xb8,SMALL),('z230',0xb9,LARGE)]:
        # Unchanged capture RTL. Bind these fixtures to new pins at packaging.
        data=(source/(key+'-gameplay.bin')).read_bytes()
        name=key[:-2]
        picture=render(source,key,1160,arm,{TREE:(chip,20,18,1)},(TREE,crc32(rom(name).read_bytes())),data[1800:263944])
        assert picture['status']=='match',picture
        report[name]=dict(picture=picture)
        print(key,picture['status'],flush=True)
        ack={}
        parts=fields(key,OUT=source,edition=1160)
        for mode in ('debug','release'):
            for link,tree,role in [(BASE,old,'legacy'),(arm,core/TREE,'merged')]:
                layout=Machine(link/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
                stream=[blocks(parts,generation=g) for g in (1,2,3)]
                trial=mode+'-'+role
                result=consume(link,mode,stream,layout,core/'cpu'/key/trial,board=chip,sink=tree/'sink-program.hex')
                assert all(r['packets']>0 and 'seal' in r['clocks'] for r in result)
                ack[trial]=[r['final'] for r in result]
            assert ack[mode+'-legacy']==ack[mode+'-merged']
        report[name]['final_ack']=ack
    (arm/'pictures.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm,core)
        elif action=='geometry':geometry(arm,extra={0xb8:68,0xb9:64})
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='display':display(arm,core)
        elif action=='menu':menu(core,[TREE],settle=False,client_root=PROBES)
        else:raise ValueError(action)
