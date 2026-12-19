# SPDX-License-Identifier: MIT
"""Both linked ARM images, MMC1 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1334 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1334 import GAMES,CARTS,rom,SAVE,LEGACY
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,state,debug_crc
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m1.bi3','nes-su.bi3'}


def variants(arm):
    cases=0
    for key in ('zelda','jesus','ff'):
        h=rom(key).read_bytes()[:16]
        raw=h+bytes(range(256))*(h[4]*64)
        assert crc32(raw) not in [crc for _,crc in GAMES.values()]
        board=CARTS[GAMES[key][0]][0]
        for mode in ('debug','release'):select(arm,mode,raw,board,IMAGE)
        assert debug_first_data(arm,raw,board,IMAGE)[-1]==0x61
        assert run(board,arm,1,raw=raw,image=IMAGE)['menu_released']
        cases+=1
    return dict(accepted=cases)


def separate(arm):
    # Same PRG capacity, four WRAM banks. Keep both the known iNES cart
    # and an explicit NES 2.0 descriptor on the existing SXROM path.
    from pathlib import Path
    controls={0x6f8906ad,0xa650a46c}
    report={}
    for f in (Path.home()/'Downloads/test').glob('*.nes'):
        raw=f.read_bytes()
        crc=crc32(raw)
        if crc not in controls:continue
        path='/sd2snes/nes-sx.bi3'
        for mode in ('debug','release'):
            select(arm,mode,raw,0x86,path)
        assert debug_crc(raw,arm,0x86)==1
        assert run(0x86,arm,1,raw=raw,image=path)['menu_released']
        report[f'{crc:08x}']=path
    assert len(report)==len(controls)
    (arm/'separate.json').write_text(json.dumps(report,indent=2))


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1334').encode() in fw)==(mode=='debug')
        report[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),**selectors(arm,mode,BASE))
        print(mode,len(fw),flush=True)
    assert report['debug']['ids']==report['release']['ids']
    for key,(board,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        chip=CARTS[board][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            if key in LEGACY:
                for path in (BASE,arm):select(path,mode,raw,0x86,'/sd2snes/nes-sx.bi3')
            else:
                select(BASE,mode,raw,chip,'/sd2snes/nes-'+board+'.bi3')
                select(arm,mode,raw,chip,IMAGE)
        args=dict(raw=raw,image=IMAGE)
        d=run(chip,arm,1,**args,slot_replies=[bytes([chip,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(chip,arm,1,**args,wrong_ms_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        if key in LEGACY:
            assert debug_crc(raw,arm,0x86,reentry=False,initial_image=b'/sd2snes/nes-sx.bi3',
                             resolved=chip,image=IMAGE.encode())==IMAGE.encode()
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1333.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def clip(core):
    import shutil
    from prepare_compat1070 import OUT as baseline
    from prepare_boards1334 import program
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
    for key in SAVE:
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        data=(core/(key+str(SAVE[key])+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,restore_root=dst,
                             mode=mode,has_battery=bool(raw[6]&2),gameplay=data)==data
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=8192 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    # The representative 512 KiB scene has no battery. Also exercise
    # the 512 KiB battery configuration with a synthetic save pattern.
    name,crc=GAMES['ff']
    raw=rom('ff').read_bytes()
    assert raw[6]&2 and crc32(raw)==crc
    for mode in ('debug','release'):
        for src,dst in ((BASE,arm),(arm,BASE)):
            assert state(CARTS[name][0],crc,len(raw)-16,21264,root=src,restore_root=dst,
                         mode=mode,has_battery=True)==21264
    report['ff']=dict(crc32=f'{crc:08x}',synthetic=True,bidirectional=True,battery_bytes=8192)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='separate':separate(arm)
        elif action=='saves':saves(arm,core)
        elif action=='clip':clip(core)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
