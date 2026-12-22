# SPDX-License-Identifier: MIT
"""Both linked ARM images, FME-7 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1333 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1333 import GAMES,CARTS,rom,SAVE
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-fm1.bi3','nes-fme.bi3'}


def variants(arm):
    from check_surom1085 import Machine,drive,classify
    cases=rejected=0
    for pages,sub,board in ((16,0,0xa6),(32,0,0x93)):
        for ext in (0,8):
            for work in (0,1):
                h=bytearray(b'NES\x1a'+bytes((8,pages,0x50,0x40|ext))+bytes(8))
                if ext:h[8],h[10]=sub<<4,7*work
                else:h[8]=work
                raw=bytes(h)+bytes(range(256))*(512+pages*32)
                assert crc32(raw) not in [crc for _,crc in GAMES.values()]
                if ext and not work:
                    for base in (BASE,arm):
                        for mode in ('debug','release'):
                            m=Machine(base/mode/'link/src',drive(raw))
                            assert not classify(m,bytes(h),len(raw))
                    rejected+=1
                    continue
                for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
                assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
                assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
                cases+=1
    assert (cases,rejected)==(6,2)
    return dict(accepted=cases,unsupported_no_work_ram=rejected)


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1333').encode() in fw)==(mode=='debug')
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
            d[stage]=run(chip,arm,1,**args,wrong_fme_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1332.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def clip(core):
    import shutil
    from prepare_compat1070 import OUT as baseline
    from prepare_boards1333 import program
    from test_clip1070 import run as test
    d=core/'client'
    d.mkdir(exist_ok=True)
    shutil.copyfile(baseline/'client/body.bin',d/'body.bin')
    image=bytes.fromhex((core/TREE/'sink-program.hex').read_text())
    assert image==program()
    rom=bytearray((baseline/'client/sink165.sfc').read_bytes())
    assert rom[:0x13c0]==image[:0x13c0] and rom[-64:]==image[0x13c0:0x1400]
    rom[:len(image)]=image
    (d/'sink165.sfc').write_bytes(rom)
    # CMP overwrites carry. Check the entire 16-bit input domain.
    for a in range(65536):
        pc=0x1a40
        while image[pc]==0xc9:
            assert image[pc+3:pc+6]==b'\xd0\x04\xa9' and image[pc+8]==0x6b
            if a==int.from_bytes(image[pc+1:pc+3],'little'):
                value=int.from_bytes(image[pc+6:pc+8],'little')
                assert value=={24:17,26:16,28:1,30:0}[a]
                break
            pc+=9
        else:
            assert image[pc:pc+2]==b'\x18\x6b' and a not in (24,26,28,30)
    (core/'clip.json').write_text(json.dumps(test(OUT=core)))


def saves(arm,core):
    report={}
    for key,(name,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        data=(core/(key+str(SAVE[key])+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=False,gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=0)
        print('PASS',key,'slot, no battery',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='saves':saves(arm,core)
        elif action=='clip':clip(core)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
