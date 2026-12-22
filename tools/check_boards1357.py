# SPDX-License-Identifier: MIT
"""Run the linked ARM firmware against a FAT disk and modeled cartridge."""
import sys,json,struct,hashlib,shutil
from zlib import crc32
from prepare_boards1357 import BASE,OUT,NAME,REPO,TREE,PROBES,B16,B159
from test_boards1357 import GAMES,CARTS,rom,KEYS,scene,bd,fc
from check_boards1349 import geometry
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-b16u.bi3','nes-b159u.bi3'}


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1357').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key in KEYS:
        raw=rom(key).read_bytes()
        chip=CARTS[GAMES[key][0]][0]
        first=chip if key in ('db','knight') else 0xaa
        image=IMAGE
        for mode in ('debug','release'):
            select(arm,mode,raw,first,IMAGE)
        args=dict(raw=raw,image=image)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,**{'wrong_band_id' if chip==0xa9 else 'wrong_fcg_id':stage})
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,first,reentry=False,resolved=chip,initial_image=IMAGE.encode(),image=image.encode())==image.encode()
        d['debug_first_data']=debug_first_data(arm,raw,chip,image)
        if key!='knight':
            bad=raw[:-1]+bytes([raw[-1]^1])
            assert not debug_crc(bad,arm,first)
            assert run(first,arm,1,raw=bad,reject_crc=True)['rejected_before_start']
        header={0xaa:'0218500020',0xa9:'f298000010'}.get(chip,'0018400000')
        explicit=raw[:6]+bytes.fromhex(header)+raw[11:]
        for mode in ('debug','release'):
            select(arm,mode,explicit,chip,IMAGE)
        assert run(chip,arm,1,raw=explicit,image=image)['menu_released']
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1356.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def reselect(arm):
    """Keep MCU RAM and a single FAT volume across five menu returns."""
    from check_ff3_sd1043 import Machine,fat16
    disk=fat16()
    cluster=2
    carts={}
    for i,key in enumerate(KEYS):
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
    for key in KEYS+KEYS[:1]:
        chip,raw,filename=carts[key]
        image=IMAGE
        result=run(chip,arm,1,raw=raw,image=image,session=session,filename=filename,
                   slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        assert result['menu_released']
        battery=session.u.mem_read(session.sym['nes_cart_battery'],1)[0]
        assert battery==(2 if chip in (0xa9,0xaa) else 0)
        history.append(dict(game=key,board=chip,battery=battery,commands=result['commands']))
        print('PASS reselect',key,flush=True)
    (arm/'reselect.json').write_text(json.dumps(history,indent=2))


def saves(arm):
    report={}
    for key,(name,crc) in GAMES.items():
        chip=CARTS[name][0]
        raw=rom(key).read_bytes()
        old=(B159 if chip==0xa9 else B16).parents[1]/(scene(key)+'-gameplay.bin')
        data=old.read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        battery=chip in (0xa9,0xaa)
        size={0xa9:128,0xaa:256}.get(chip,0)
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(chip,crc,len(raw)-16,len(data),root=src,restore_root=dst,
                    mode=mode,has_battery=battery,battery_bytes=size or 8192,
                    gameplay=data,check_lengths=True,other_cart=(chip if len(raw)!=524304 else (0xaa if chip==0xab else 0xab),524288))==data
                print('PASS',key,mode,src.parent.name,dst.parent.name,flush=True)
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                        bidirectional=True,battery_bytes=size)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


def picture(arm,core,game):
    from compare_cart120 import render
    from package_cart1113 import compare_picture
    from consumer_galaga1310 import run as consume
    from wire_galaga1304 import Machine,palette,blocks
    from plan_cart1106 import fields
    target='z3' if game=='battle' else game
    name,crc=GAMES[target]
    key=scene(target) if game!='battle' else game
    chip,p,c,_=CARTS[name]
    old=B159 if chip==0xa9 else B16
    reference=(bd if chip==0xa9 else fc).CAP/'following'/(key+'.png')
    if game=='battle':
        reference=fc.CAP/'battle/following/z3.png'
        data=(PROBES/'nes-cart1143/slot-gameplay.bin').read_bytes()
        for mode in ('debug','release'):
            assert state(chip,crc,len(rom(target).read_bytes())-16,len(data),root=BASE,restore_root=arm,
                         mode=mode,has_battery=True,battery_bytes=256,gameplay=data)==data
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(reference,core/'following'/(key+'.png'))
    raw=rom(target).read_bytes()
    pic=render(core,key,1357,arm,CARTS,(name,crc),raw[16+(1<<p):])
    print(key,pic,flush=True)
    n,diff=compare_picture(core,key)
    assert n==57344 and all(v['valid'] and v['plans'] and not v['reconstructed_mismatches']
                             for v in pic['plans'].values())
    assert pic['plans']['debug']==pic['plans']['release']
    prior=old.parents[1]
    assert (prior/(key+'-pins.txt')).read_bytes()==(core/(key+'-pins.txt')).read_bytes()
    assert fields(key,OUT=prior,edition=1323 if chip==0xa9 else 1354)==fields(key,OUT=core,edition=1357)
    ack={}
    parts=fields(key,OUT=core,edition=1357)
    for mode in ('debug','release'):
        for link,tree,role in [(BASE,old,'legacy'),(arm,core/TREE,'merged')]:
            layout=Machine(link/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            trial=mode+'-'+role
            result=consume(link,mode,stream,layout,core/'cpu'/key/trial,board=chip,sink=tree/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in result)
            ack[trial]=[r['final'] for r in result]
        assert ack[mode+'-legacy']==ack[mode+'-merged']
    (arm/(game+'-picture.json')).write_text(json.dumps(dict(picture=pic,final_ack=ack),indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='reselect':reselect(arm)
        elif action in GAMES or action=='battle':picture(arm,core,action)
        elif action=='saves':saves(arm)
        elif action=='geometry':geometry(arm,bandai=True,extra={0xb8:68,0xb9:64,0xaa:72,0x83:64,0xa1:68,0x7c:80,0x8b:84})
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
