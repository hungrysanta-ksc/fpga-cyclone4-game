# SPDX-License-Identifier: MIT
"""Both linked ARM images, AxROM/UxROM modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1344 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1344 import GAMES,CARTS,rom,SCENES,au,family
from check_boards1311 import selectors
from check_boards1343 import geometry
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,debug_crc
from check_cart_state1059 import state
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-au.bi3','nes-axu.bi3'}


def fixed_cases(arm):
    cases=0
    for key in au.GAMES:
        h=bytearray(rom(key).read_bytes()[:16])
        board=CARTS[GAMES[key][0]][0]
        subs=(0,1,2) if key=='rash' else (h[8]>>4,)
        for sub in subs:
            if key=='rash':
                h[7],h[8],h[11]=8,sub<<4,7
            raw=bytes(h)+bytes(range(256))*(h[4]*64)
            assert crc32(raw) not in [crc for _,crc in GAMES.values()]
            for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
            assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
            assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
            cases+=1
    assert cases==7
    return cases


def variants(arm):
    cases=0
    caseset=[(0xa4,p,m,sub) for p in (2,4,8,16) for m in (0,1) for sub in (1,2)]
    for board,p,m,sub in caseset+[(0x82,32,0,1)]:
        h=b'NES\x1a'+bytes([p,0,0x70 if board==0x82 else 32+m,8,sub<<4,0,0,7,0,0,0,0])
        raw=h+bytes(range(256))*(p*64)
        for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
        assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
        assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
        cases+=1
    return dict(accepted=cases+fixed_cases(arm))


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1344').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(BASE,mode,raw,chip,'/sd2snes/nes-'+('au' if key in au.GAMES else 'axu')+'.bi3')
            select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_axu_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1343.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def saves(arm):
    report={}
    for scene,key in SCENES.items():
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        # Require this exact prior gameplay payload again in the new RTL run.
        data=(family(key).OUT/'trial01'/(scene+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert len(raw)==16+(raw[4]<<14)
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),src,8192,mode,
                             has_battery=bool(raw[6]&2),gameplay=data,restore_root=dst)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


def left_edge(core):
    # Test the actual mask subroutine at $9a40 and the six-byte $212e write
    # from this build. End that isolated write with the fixture's own RTS.
    from test_clip1070 import run as clip
    client=core/'client'
    client.mkdir(exist_ok=True)
    program=bytes.fromhex((core/TREE/'sink-program.hex').read_text())
    rom=bytearray([255])*32768
    rom[:len(program)]=program
    rom[-64:]=program[0x13c0:0x1400]
    direct=bytes.fromhex("ad 3a 12 8d 2e 21")
    assert program.count(direct)==1
    at=program.index(direct)
    (client/'sink165.sfc').write_bytes(rom)
    (client/'body.bin').write_bytes(program[at:at+len(direct)]+bytes([0x60]))
    (core/'left.json').write_text(json.dumps(clip(core)))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm)
        elif action=='left':left_edge(core)
        elif action=='geometry':geometry(arm)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
