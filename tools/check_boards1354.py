# SPDX-License-Identifier: MIT
"""Run the linked ARM firmware against a FAT disk and modeled cartridge."""
import sys,json,struct,hashlib,shutil
from play_cart1142 import rom as zrom
from zlib import crc32
from prepare_boards1354 import BASE,OUT,NAME,REPO,TREE,PROBES,EEP,FCG
from play_boards1354 import GAMES,CARTS,rom,CAP
from check_boards1349 import geometry
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-b16e.bi3','nes-f16.bi3'}


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1354').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key in ('db','dai','z3','z1'):
        raw=rom(key).read_bytes() if key!='z1' else zrom(key).read_bytes()
        chip={'db':0xac,'dai':0xab,'z3':0xaa,'z1':0xa9}[key]
        first=0xac if key=='db' else 0xaa
        image='/sd2snes/nes-b159u.bi3' if key=='z1' else IMAGE
        for mode in ('debug','release'):
            select(arm,mode,raw,first,IMAGE)
        args=dict(raw=raw,image=image)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,**{'wrong_band_id' if key=='z1' else 'wrong_fcg_id':stage})
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,first,reentry=False,resolved=chip,initial_image=IMAGE.encode(),image=image.encode())==image.encode()
        d['debug_first_data']=debug_first_data(arm,raw,chip,image)
        bad=raw[:-1]+bytes([raw[-1]^1])
        assert not debug_crc(bad,arm,first)
        assert run(first,arm,1,raw=bad,reject_crc=True)['rejected_before_start']
        if chip!=0xa9:
            explicit=raw[:6]+bytes.fromhex('0218500020' if chip==0xaa else '0018400000')+raw[11:]
            for mode in ('debug','release'):
                select(arm,mode,explicit,chip,IMAGE)
            assert run(chip,arm,1,raw=explicit,image=image)['menu_released']
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1352.json').read_bytes())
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
    for i,(key,chip) in enumerate([('db',0xac),('dai',0xab),('z3',0xaa),('z1',0xa9)]):
        data=zrom(key).read_bytes() if key=='z1' else rom(key).read_bytes()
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
    for key in ('db','dai','z3','z1','z3'):
        chip,raw,filename=carts[key]
        image=IMAGE if chip!=0xa9 else '/sd2snes/nes-b159u.bi3'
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
        old=PROBES/('nes-cart1142/z3-gameplay.bin' if key=='z3' else f'nes-window1311/pilot02/{key}16-gameplay.bin')
        data=old.read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        battery=chip==0xaa
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(chip,crc,len(raw)-16,len(data),root=src,restore_root=dst,
                    mode=mode,has_battery=battery,battery_bytes=256 if battery else 8192,
                    gameplay=data,check_lengths=True,other_cart=((0xaa if chip==0xab else 0xab,524288) if dst==arm else None))==data
                print('PASS',key,mode,src.parent.name,dst.parent.name,flush=True)
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                        bidirectional=True,battery_bytes=256 if battery else 0)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


def picture(arm,core,game,battle=False):
    from compare_cart120 import render
    from package_cart1113 import compare_picture
    from consumer_galaga1310 import run as consume
    from wire_galaga1304 import Machine,palette,blocks
    from plan_cart1106 import fields
    name,crc=GAMES[game]
    eeprom=game=='z3'
    key=game if eeprom else game+'16'
    chip,p,c,_=CARTS[name]
    reference=CAP/'following'/(key+'.png')
    if battle:
        reference=CAP/'battle/following/z3.png'
        key='battle'
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(reference,core/'following'/(key+'.png'))
    raw=rom(game).read_bytes()
    pic=render(core,key,1354,arm,CARTS,(name,crc),raw[16+(1<<p):])
    print(key,pic,flush=True)
    n,diff=compare_picture(core,key)
    assert n==57344 and all(v['valid'] and v['plans'] and not v['reconstructed_mismatches']
                             for v in pic['plans'].values())
    assert pic['plans']['debug']==pic['plans']['release']
    if battle:
        prior=json.loads((REPO/'analysis/nes-cart1143.json').read_bytes())['display']['f1800']
        for field in ('reference_pixels','reference_diff','differing_lines','pin_sha256'):
            assert pic[field]==prior[field],field
        assert pic['plans']==prior['final_arm']
        data=(PROBES/'nes-cart1143/slot-gameplay.bin').read_bytes()
        for mode in ('debug','release'):
            assert state(chip,crc,len(raw)-16,len(data),root=BASE,restore_root=arm,mode=mode,
                         has_battery=True,battery_bytes=256,gameplay=data)==data
        game='battle'
    elif eeprom:
        prior=json.loads((REPO/'analysis/nes-cart1142.json').read_bytes())['display']['z3']
        assert [[x,y,c.decode(),v] for x,y,c,v in diff]==prior['differences']
    else:
        prior=json.loads((REPO/'analysis/nes-boards1311.json').read_bytes())['games'][name]
        assert not diff and pic['pin_sha256']==prior['display']['pin_sha256']
    ack={}
    parts=fields(key,OUT=core,edition=1354)
    for mode in ('debug','release'):
        for link,tree,role in [(BASE,EEP if eeprom else FCG,'legacy'),(arm,core/TREE,'merged')]:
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
        elif action=='battle':picture(arm,core,'z3',battle=True)
        elif action in GAMES:picture(arm,core,action)
        elif action=='saves':saves(arm)
        elif action=='geometry':geometry(arm,extra={0xb8:68,0xb9:64,0xaa:72})
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
