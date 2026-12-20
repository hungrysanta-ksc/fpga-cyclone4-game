# SPDX-License-Identifier: MIT
"""Both linked ARM images, MMC1 modes and slot interchange."""
import sys,json,struct,hashlib
from zlib import crc32
from prepare_boards1336 import BASE,OUT,NAME,REPO,TREE,PROBES
from play_boards1336 import GAMES,CARTS,rom,SAVE
import play_boards1334 as ms
from check_boards1311 import selectors
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,fat16,debug_crc
from check_ff12_slot1066 import boot
from check_cart1102 import menu

IMAGE='/sd2snes/'+NAME
RETIRED={'nes-sx.bi3','nes-sx16.bi3'}


def variants(arm):
    cases=0
    for key in ('tenchi','fftwo'):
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
    report={}
    for key in sorted(ms.LEGACY):
        raw=ms.rom(key).read_bytes()
        for mode in ('debug','release'):select(arm,mode,raw,0x86,IMAGE)
        final=b'/sd2snes/nes-ms.bi3'
        assert debug_crc(raw,arm,0x86,reentry=False,initial_image=IMAGE.encode(),
                         resolved=0x8f,image=final)==final
        report[key]=final.decode()
    (arm/'separate.json').write_text(json.dumps(report,indent=2))


def check(arm):
    report={}
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1336').encode() in fw)==(mode=='debug')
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
            d[stage]=run(chip,arm,1,**args,wrong_ms_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,chip)==1
        d['debug_first_data']=debug_first_data(arm,raw,chip,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    report['variants']=variants(arm)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))
    prior=json.loads((REPO/'analysis/nes-boards1335.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


def roundtrip(src,dst,mode,name,crc,data):
    disk=fat16()
    def cold(path):
        machine=boot(path,mode,disk,name+'.nes')
        machine.rom(crc)
        machine.u.mem_write(machine.sym['nes_board_id'],bytes([CARTS[name][0]]))
        machine.u.mem_write(machine.sym['nes_cart_battery'],bytes([2]))
        machine.state=bytearray(len(data))
        return machine
    m=cold(src)
    m.state[:]=data
    assert m.call("nes_menu_state_io",1,0,live=True,instructions=480000000)==1 and m.writes
    assert m.call("nes_menu_state_resume")==1
    battery=bytes((i^(i>>8)^(i>>13))&255 for i in range(32768))
    m.battery[:]=battery
    assert m.call("nes_menu_state_io",0,0,live=True,instructions=480000000)==1
    m=cold(dst)
    assert m.call("nes_restore_boot_battery",instructions=720000000)==1 and m.battery==battery and not m.flags
    m=cold(dst)
    m.u.mem_write(m.sym["ff3_next_slot"],b"\1")
    m.dark=72
    assert m.call("nes_restore_boot_battery",instructions=720000000)==1
    assert m.early==[0]*72 and m.state==data and not m.flags and not m.writes
    m.rom(crc^1)
    assert m.call("nes_menu_state_io",1,1,live=True)==0


def saves(arm,core):
    report={}
    for key in SAVE:
        name,crc=GAMES[key]
        raw=rom(key).read_bytes()
        data=(core/(key+str(SAVE[key])+'-gameplay.bin')).read_bytes()
        assert len(data)==(45840 if name=="sx" else 54032) and crc32(raw)==crc
        for mode in ('debug','release'):
            for src,dst in ((BASE,arm),(arm,BASE)):
                assert raw[6]&2 and len(raw)==524304
                roundtrip(src,dst,mode,name,crc,data)
        report[key]=dict(crc32=f'{crc:08x}',gameplay_payload=hashlib.sha256(data).hexdigest(),
                         bidirectional=True,battery_bytes=32768 if raw[6]&2 else 0)
        print('PASS',key,'slot',flush=True)
    (arm/'slot-checks.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='separate':separate(arm)
        elif action=='saves':saves(arm,core)
        elif action=='recent':
            from recent_boards1332 import test
            report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
            (arm/'recent.json').write_text(json.dumps(report,indent=2))
        elif action=='menu':menu(core,[TREE],client_root=PROBES)
        else:raise ValueError(action)
