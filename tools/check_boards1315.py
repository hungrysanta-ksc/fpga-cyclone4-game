"""Verify the real PPU pixel stream against the two shipping ARM planners."""
import shutil
import sys
from test_boards1315 import OUT,source,slots
from test_boards1312 import rom,CARTS,GAMES
from check_boards1314 import patch_check
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from check_ff12_slot1066 import boot,install,load,fat16


def physical(arm):
    pair=slots()
    data=pair[4].read_bytes()[36:]
    for mode in ('debug','release'):
        def machine():
            m=boot(arm,mode,disk,rom('dec').name)
            m.rom(0x406d4c9c)
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x98]))
            m.u.mem_write(m.sym['nes_cart_battery'],bytes([0]))
            m.state=bytearray(len(data))
            m.battery=bytearray(8192)
            return m
        for gen in (3,4):
            disk=fat16()
            install(machine(),pair[gen].read_bytes(),pair[gen].name.replace(' (1).nsv','.nsv'))
            m=machine()
            assert load(m,0) and not m.flags and not m.writes and m.state==data
            print('PASS slot',mode,gen,len(data),flush=True)
    return dict(payload=len(data),crc32='aa26cc33',generations=[3,4],slot=1)


def frame(core,arm,key):
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(source(key)/f'f{int(key[1:])+1}.png',core/f'following/{key}.png')
    n,diff=compare_picture(core,key)
    print(key,n,len(diff),diff[:3],flush=True)
    if key=='f372':assert not diff
    assert all(200<=x<=235 and 128<=y<=135 for x,y,_,_ in diff),diff[:8]
    pins=(core/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert n==len(pixels)==57344
    parts=fields(key,OUT=core,edition=1315)
    print(list(map(len,parts)))
    plans={}
    if parts[0]:
        for mode in ('debug','release'):
            hook=inspect_plans({key:pixels},rom('dec').read_bytes()[262160:],explicit_alt=True)
            plans[mode]=execute(arm,mode,key,parts,CARTS=CARTS,GAMES={key:GAMES['dec']},
                                inspect_frame=patch_check(hook) if parts[7] else hook)
            print(mode,plans[mode],flush=True)
    return dict(pixels=n,mesen_diff=len(diff),arm=plans)


if __name__=='__main__':
    for key in sys.argv[3:]:
        if key=='slots':physical(OUT/sys.argv[2])
        else:frame(OUT/sys.argv[1],OUT/sys.argv[2],key)
