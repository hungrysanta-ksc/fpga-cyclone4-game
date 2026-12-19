"""Keep the unchanged game pixels separate from the corrected capture tap."""
from pathlib import Path
import zlib
import shutil
import sys
from test_boards1313 import OUT, slot, rom
from check_ff12_slot1066 import boot,install,load,fat16
from package_cart1113 import compare_picture
from package_boards1311 import sha, passed
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields, execute


def physical(arm):
    data=slot()
    path=next(p for p in (Path.home()/'Downloads').glob('406d4c9c-80000-1b-*.nsv')
              if p.read_bytes()[36:]==data)
    assert sha(path.read_bytes()[36:])==sha(data)
    for mode in ('debug','release'):
        disk=fat16()
        def machine():
            m=boot(arm,mode,disk,rom('dec').name)
            m.rom(0x406d4c9c)
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x98]))
            m.u.mem_write(m.sym['nes_cart_battery'],bytes([0]))
            m.state=bytearray(len(data))
            m.battery=bytearray(8192)
            return m
        install(machine(),path.read_bytes(),path.name)
        m=machine()
        assert load(m,0) and not m.flags and not m.writes and m.state==data
        print('PASS slot',mode,len(data),flush=True)
    return dict(payload=len(data),crc32=f'{zlib.crc32(data):08x}',generation=2,slot=1)


def frame(arm,key,link=None,*,edition=1313):
    before=OUT/'case01'
    base='new' if key=='roundtrip' else key
    old=(before/(base+'-pins.txt')).read_bytes()
    if key=='roundtrip':
        assert old==(before/'old-pins.txt').read_bytes()
        assert 'patcherr=08' in (before/'replay-1313-old-vsim.log').read_text(errors='replace')
    pins=(arm/(key+'-pins.txt')).read_bytes()
    pixels=bytearray()
    changed=set()
    for line,prior in zip(pins.splitlines(),old.splitlines(),strict=True):
        gap,bits,y,x,c=line.split()
        g,b,r,d,color=prior.split()
        assert (gap,y,x,c)==(g,r,d,color)
        assert bits[:-207]==b[:-207] and bits[-204:]==b[-204:]
        if bits!=b:changed.add(int(y,16))
        if 8<=int(y,16)<232 and 2<=int(x,16)<258:
            pixels.append(int(c,16))
    assert len(pixels)==57344
    if key!='roundtrip':
        (arm/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/f'f{int(key[1:])+1}.png',arm/f'following/{key}.png')
        n,diff=compare_picture(arm,key)
        assert n==len(pixels) and not diff,diff[:3]
    oldlog=(before/f'replay-1313-{base}-vsim.log').read_text(errors='replace')
    if base!='f650':
        assert 'patcherr=08' in oldlog and 'valid=0' in oldlog
    replay=passed(arm,f'replay-{edition}-'+key,'replay normal=')
    assert replay.endswith('valid=1'),replay
    parts=fields(key,OUT=arm,edition=edition)
    result={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},rom('dec').read_bytes()[262160:],explicit_alt=True)
        plan=execute(link or arm,mode,key,parts,CARTS={'m4v':(0x98,18,18,1)},
                     GAMES={key:('m4v',0x406d4c9c)},inspect_frame=hook)
        assert plan['valid'] and not plan['reconstructed_mismatches'],plan
        result[mode]=plan
    assert result['debug']==result['release']
    return dict(before_valid='patcherr=08' not in oldlog,original_pixels_unchanged=True,
                changed_tap_lines=len(changed),replay=replay,mesen_diff=0 if key!='roundtrip' else None,
                arm=result)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        print(physical(root) if key=='slot' else frame(root,key))
