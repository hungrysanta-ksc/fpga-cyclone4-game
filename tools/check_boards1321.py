# SPDX-License-Identifier: MIT
"""Check linked ARM row planning with the saved first boss scene."""
import sys,shutil,struct
from test_boards1321 import OUT,PRIOR,slot,rom,CARTS,GAMES
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from check_ff12_slot1066 import boot,install,load,fat16
from check_boards1320 import suite,old,menu
from unittest.mock import patch


def physical(arm):
    data=slot()
    blob=struct.pack('<9I',0x5353454e,1,0x394fd25a,0x60000,1,21264,4,0x6c7cdf72,0x0d808df6)+data
    for mode in ('debug','release'):
        def machine():
            m=boot(arm,mode,disk,rom('joe').name)
            m.rom(0x394fd25a)
            m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',0x60000))
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x97]))
            m.u.mem_write(m.sym['nes_cart_battery'],bytes([0]))
            m.state=bytearray(len(data))
            m.battery=bytearray(8192)
            return m
        disk=fat16()
        install(machine(),blob,'394fd25a-60000-1b-G.I. Joe (.nsv')
        m=machine()
        assert load(m,0) and not m.flags and not m.writes and m.state==data
    return dict(payload=len(data),crc32='6c7cdf72',generation=4,slot=1)


def verify_layers(inspect):
    def attach(key,m,writer,out,video):
        finish=inspect(key,m,writer,out,video)
        def verify(scroll,geometry):
            maps=struct.unpack('<2048H',m.u.mem_read(out+video['map'],4096))
            raster=geometry[2]
            raw=geometry[-1]
            blank=geometry[5][0]
            assert len(raw)<=1792
            rows=[]
            for y,r in enumerate(raster):
                if r>>49&1:
                    i=((r>>50)&7)*256
                    if any(v!=blank for v in raw[i:i+256]):
                        rows.append(y)
                        continue
                elif (r>>36)&8:continue
                h,v=scroll[y]
                assert h==0 and ((v+y+1)&255)>=248 and not any(maps[992:1024])
            if rows:
                for table in range(3):
                    t=m.u.mem_read(out+2048+table*81,81)
                    decoded=[]
                    for i in range(0,80,5):
                        if not t[i]:break
                        assert t[i]<=127
                        decoded.extend([t[i+1]]*t[i])
                    assert decoded==[int(y in rows)*3 if table<2 else (1 if y in rows else 17) for y in range(224)]
                chrdata=m.u.mem_read(out,2048)
                for j,y in enumerate(rows):
                    assert scroll[y][0]==0 and (scroll[y][1]+y+1)&255==j
                    start=((raster[y]>>50)&7)*256
                    for x in range(256):
                        off=(x>>3)*64+j*2
                        c=sum(((chrdata[off+(p//2)*16+(p%2)]>>(7-x%8))&1)<<p for p in range(8))
                        assert c==64+raw[start+x]
            return dict(finish(scroll,geometry),verified_raw_pixels=len(rows)*256)
        return verify
    return attach


def frame(root,arm,key):
    parts=fields(key,OUT=root,edition=1321)
    assert len(parts[4])==224,key
    pins=(root/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    report=dict(raw=len(parts[7])//256,sprite_only=sum((v>>36)&255==16 for v in parts[4]),arm={})
    if key.startswith('f'):
        (root/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/f'f{int(key[1:])+1}.png',root/f'following/{key}.png')
        n,diff=compare_picture(root,key)
        assert n==57344
        report['mesen_diff']=len(diff)
        report['mesen_lines']=sorted({y for x,y,c,v in diff})
    game=key.split('-')[0]
    actual=game if game in GAMES else 'joe'
    offset=16+(1<<CARTS[GAMES[actual][0]][1])
    for mode in ('debug','release'):
        delta=[]
        hook=inspect_plans({key:pixels},rom(actual).read_bytes()[offset:],explicit_alt=True,differences=delta)
        r=execute(arm,mode,key,parts,CARTS=CARTS,GAMES={game:GAMES[actual]},
                  inspect_frame=verify_layers(hook) if game not in GAMES else hook)
        print(key,mode,r,delta[:6],flush=True)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0 and not delta
        report['arm'][mode]=r
    assert report['arm']['debug']==report['arm']['release']
    return report


if __name__=='__main__':
    core,arm=[OUT/s for s in sys.argv[1:3]]
    for key in sys.argv[3:]:
        if key=='check':
            with suite(),patch.object(old,'BASE',PRIOR/'trial02'):
                old.check(arm,1321)
        elif key=='menu':menu(core,['m4h'],settle=True,client_root=OUT.parent)
        else:print(physical(arm) if key=='slots' else frame(core,arm,key))
