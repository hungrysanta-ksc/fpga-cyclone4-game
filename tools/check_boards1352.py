# SPDX-License-Identifier: MIT
from prepare_boards1352 import OUT,PRIOR,TREE,NAME,REPO,PROBES
from test_boards1352 import slot
from check_boards1351 import check,geometry,saves,menu,rom,crc32,state
import json,sys,shutil


def test_arm(arm,core):
    check(arm,edition=1352,baseline=PRIOR/'arm02',retired=set())
    geometry(arm,extra={0xb8:68,0xb9:64})
    saves(arm,core)
    for i in (1,2):
        data=slot(i)
        for mode in ('debug','release'):
            assert state(0xb9,0xbc1f179e,0x100000,len(data),PRIOR/'arm02',16384,mode,has_battery=True,
                         gameplay=data,restore_root=arm,check_lengths=True,other_cart=(0xb8,0x100000))==data
            print('PASS user payload',i,mode,flush=True)



def packets(arm,core,key,chip,parts,mode):
    from consumer_galaga1310 import run
    from wire_galaga1304 import Machine,palette,blocks
    layout=Machine(arm/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    stream=[blocks(parts,generation=g) for g in (1,2,3)]
    result=run(arm,mode,stream,layout,core/'cpu'/key/mode,board=chip,sink=core/TREE/'sink-program.hex')
    assert all(r['packets']>0 and 'seal' in r['clocks'] for r in result)
    return [r['final'] for r in result]


def picture(arm,core,key):
    from compare_cart120 import render
    from plan_cart1106 import fields,execute
    from check_tenchi1071 import inspect_plans
    from package_cart1113 import compare_picture
    import scene_cart1160 as scene
    z=key.startswith('slot')
    tag='z2' if z else 'gaiden'
    chip=185 if z else 184
    scene.OUT=OUT/'idle'
    src=slot(int(key[-1])) if z else scene.scene(tag,key)
    dest=core/'following'
    dest.mkdir(exist_ok=True)
    shutil.copyfile((OUT/key/'2.png') if z else (scene.OUT/'following'/(key+'.png')),dest/(key+'.png'))
    pattern=src[1800:263944]
    carts={TREE:(chip,20,18,1)}
    game=(TREE,crc32(rom(tag).read_bytes()))
    d=render(core,key,1352,arm,carts,game,pattern)
    print(key,str(d)[:720],flush=True)
    if 'plans' in d:
        parts=fields(key,OUT=core,edition=1352)
        pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(core/(key+'-pins.txt')).read_bytes().splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        for mode in ('debug','release'):
            screens={}
            hook=inspect_plans({key:pixels},pattern,explicit_alt=True,reconstructed=screens)
            res=execute(arm,mode,key,parts,CARTS=carts,GAMES={key:game},inspect_frame=hook)
            assert res==d['plans'][mode] and len(screens[key])==57344
            n,diff=compare_picture(core,key,reconstructed=screens[key])
            print('final RGB delta',mode,len(diff),diff[:4],flush=True)
            d[mode+'_reference_diff']=len(diff)
            assert n==57344 and not diff
        if all(r['valid'] for r in d['plans'].values()):
            d['ack']={mode:packets(arm,core,key,chip,parts,mode) for mode in ('debug','release')}
    (core/(key+'.json')).write_text(json.dumps(d,indent=2))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for k in sys.argv[3:]:
        if k=='arm':test_arm(arm,core)
        elif k=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:picture(arm,core,k)
