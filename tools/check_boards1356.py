# SPDX-License-Identifier: MIT
"""Run the linked ARM firmware against a FAT disk and modeled cartridge."""
import sys,json,struct,hashlib,shutil
from cross_boards1356 import SAMPLES,GAMES,CARTS,origin,E,M,mc,eq,replay
from play_boards1356 import ALL,rom
from zlib import crc32
from prepare_boards1356 import BASE,OUT,NAME,REPO,TREE,PROBES
from check_boards1349 import geometry
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-mc3.bi3','nes-m4eq.bi3'}


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1356').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(name,crc) in ALL.items():
        raw=rom(key).read_bytes()
        assert crc32(raw)==crc
        chip=CARTS[name][0]
        old='mc3' if name in mc.CARTS else 'm4eq'
        for mode in ('debug','release'):
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+old+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,**{('wrong_mu_id' if old=='mc3' else 'wrong_latch_id'):stage})
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1355.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def reselect(arm):
    """Keep MCU RAM and a single FAT volume across five configurations."""
    from check_ff3_sd1043 import Machine,fat16
    disk=fat16()
    cluster=2
    carts={}
    for i,key in enumerate(SAMPLES):
        chip=CARTS[GAMES[key][0]][0]
        data=rom(key).read_bytes()
        name=key.upper().encode()
        offset=129*512+32*i
        disk[offset:offset+12]=name.ljust(8)+b'NES'+bytes([32])
        struct.pack_into('<HI',disk,offset+26,cluster,len(data))
        start=(159+cluster)*512
        assert start+len(data)<=len(disk)
        disk[start:start+len(data)]=data
        count=(len(data)+511)//512
        for j in range(count):
            for table in (1,65):
                struct.pack_into('<H',disk,512*table+2*cluster,0xffff if j+1==count else cluster+1)
            cluster+=1
        carts[key]=(chip,data,name+b'.NES')
    session=Machine(arm/'release/link/src',disk)
    history=[]
    for key in SAMPLES+SAMPLES[:1]:
        chip,raw,filename=carts[key]
        image=IMAGE
        result=run(chip,arm,1,raw=raw,image=image,session=session,filename=filename,
                   slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        assert result['menu_released']
        battery=session.u.mem_read(session.sym['nes_cart_battery'],1)[0]
        assert battery==raw[6]&2
        history.append(dict(game=key,board=chip,battery=battery,commands=result['commands']))
        print('PASS reselect',key,flush=True)
    (arm/'reselect.json').write_text(json.dumps(history,indent=2))


def saves(arm,core):
    report={}
    for key in SAMPLES:
        scene=key
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        data=(core/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        other=(0x7c,0xc0000) if name!='chrrom' else (0x8b,0x60000)
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert len(raw)==16+(1<<CARTS[name][1])+(1<<CARTS[name][2])
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),src,8192,mode,
                             has_battery=bool(raw[6]&2),gameplay=data,restore_root=dst,check_lengths=True,other_cart=other)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,wrong_geometry_rejected=True,header_battery=bool(raw[6]&2),battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))



def picture(arm,core,game):
    from compare_cart120 import render
    from package_cart1113 import compare_picture
    from plan_cart1106 import fields
    name,crc=GAMES[game]
    key=game
    CAP=origin(key).CAP
    if key=='cup':CAP=CAP/'extra'
    chip,p,c,_=CARTS[name]
    reference=CAP/'following'/(key+'.png')
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(reference,core/'following'/(key+'.png'))
    raw=rom(game).read_bytes()
    pic=render(core,key,1347,arm,CARTS,(name,crc),raw[16+(1<<p):])
    print(key,pic,flush=True)
    n,diff=compare_picture(core,key)
    assert n==57344 and all(v['valid'] and v['plans'] and not v['reconstructed_mismatches']
                             for v in pic['plans'].values())
    assert pic['plans']['debug']==pic['plans']['release']
    legacy=eq.OUT/'trial05/extra' if key=='cup' else origin(key).OUT/'trial01'
    edition=1347 if origin(key)==mc else 1335
    assert (legacy/(key+'-pins.txt')).read_bytes()==(core/(key+'-pins.txt')).read_bytes()
    assert fields(key,OUT=legacy,edition=edition)==fields(key,OUT=core,edition=1347)
    ack={}
    for mode in ('debug','release'):
        for link,tree,role in [(BASE,M if origin(key)==mc else E,'legacy'),(arm,core/TREE,'merged')]:
            trial=mode+'-'+role
            ack[trial]=replay(key,link,mode,tree,core/'cpu'/key/trial,core,1347)
        old=ack[mode+'-legacy']
        now=ack[mode+'-merged']
        assert all(abs(a-b)<1000 for a,b in zip(old,now))
    (arm/(game+'-picture.json')).write_text(json.dumps(dict(picture=pic,final_ack=ack),indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='reselect':reselect(arm)
        elif action in SAMPLES:picture(arm,core,action)
        elif action=='saves':saves(arm,core)
        elif action=='geometry':geometry(arm,extra={0xb8:68,0xb9:64,0xaa:72,0x83:64,0xa1:68,0x7c:80,0x8b:84})
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
