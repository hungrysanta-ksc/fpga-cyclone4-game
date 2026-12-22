"""Verify the real PPU pixel stream against the two shipping ARM planners."""
import shutil
import sys
from test_boards1315 import source,slots
from test_boards1316 import OUT,slot,OLD
from test_boards1312 import rom,CARTS,GAMES
from check_boards1314 import patch_check
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from check_ff12_slot1066 import boot,install,install_file,load,fat16


def physical(arm):
    newer=slot().read_bytes()
    older=slots()[4].read_bytes()
    name=slot().name.replace(' (1).nsv','.nsv')
    assert newer[36:]!=older[36:]
    for mode in ('debug','release'):
        def machine():
            m=boot(arm,mode,disk,rom('dec').name)
            m.rom(0x406d4c9c)
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x98]))
            m.u.mem_write(m.sym['nes_cart_battery'],bytes([0]))
            m.state=bytearray(len(newer)-36)
            m.battery=bytearray(8192)
            return m
        for both in (False,True):
            disk=fat16()
            writer=machine()
            install(writer,newer,name)
            if both:install_file(writer,older,name.replace('-1a-','-1b-'))
            m=machine()
            assert load(m,0) and not m.flags and not m.writes and m.state==newer[36:]
            print('PASS slot',mode,'pair' if both else 'single',len(m.state),flush=True)
    return dict(payload=len(newer)-36,crc32='aa12b73c',generation=5,slot=1,preferred_over=4)


def frame(core,arm,key):
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile((source(key) if key in OLD else OUT)/f'f{int(key[1:])+1}.png',core/f'following/{key}.png')
    n,diff=compare_picture(core,key)
    print(key,n,len(diff),diff[:3],flush=True)
    assert all(190<=x<=255 and 128<=y<=150 for x,y,_,_ in diff),diff[:8]
    pins=(core/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert n==len(pixels)==57344
    parts=fields(key,OUT=core,edition=1316)
    print(list(map(len,parts)))
    changes={}
    for _,b,y,x,_ in map(bytes.split,pins.splitlines()):
        x,y=int(x,16),int(y,16)
        if 8<=y<232 and 3<=x<=257 and int(b[-207:-204],2):
            assert int(b[-320:-311],2)==x-1
            changes.setdefault(y,[]).append(x-2)
    allowed={(x,y) for y in list(changes)[7:] for x in changes[y]}
    if key in OLD:allowed=set()
    assert all(192<=x<256 and 128<=y<=150 for x,y in allowed)
    plans={}
    if parts[0]:
        for mode in ('debug','release'):
            delta=[]
            hook=inspect_plans({key:pixels},rom('dec').read_bytes()[262160:],explicit_alt=True,differences=delta)
            plans[mode]=execute(arm,mode,key,parts,CARTS=CARTS,GAMES={key:GAMES['dec']},
                                inspect_frame=patch_check(hook) if parts[7] else hook)
            print(mode,plans[mode],delta[:6],flush=True)
            assert set(delta)<=allowed,(key,set(delta)-allowed)
            if mode=='debug':first=delta
            else:assert first==delta
    assert plans and plans['debug']==plans['release'] and plans['debug']['valid']
    return dict(pixels=n,mesen_diff=len(diff),arm=plans,rows=list(changes),
                difference_bounds=[(min(t),max(t)) for t in zip(*first)])


if __name__=='__main__':
    for key in sys.argv[3:]:
        if key=='slots':physical(OUT/sys.argv[2])
        else:frame(OUT/sys.argv[1],OUT/sys.argv[2],key)
