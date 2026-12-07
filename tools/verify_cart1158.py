"""Re-run checked geometry through both builds with and without row pressure."""
from prepare_cart1158 import OUT,PRIOR,GAMES,CARTS,rom,ARGS
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields,execute
from replay_cart1158 import SLOT,payload
from check_cart1102 import reload
import json,struct
REF=OUT.with_name('nes-cart1154')
MODES=('debug','release')

def real_slot(mode):
    from check_ff12_slot1066 import boot,install,load,fat16
    from package_nes_kirby1027 import digest
    disk=fat16()
    def start():
        m=boot(OUT,mode,disk,rom('zrev').name)
        m.rom(0xf6e5c1a7)
        for name,data in [('nes_board_id',bytes([0xb7])),('nes_cart_battery',bytes([2])),
                          ('nes_cart_bytes',struct.pack('<I',0x100000))]:
            m.u.mem_write(m.sym[name],data)
        m.state=bytearray(22280)
        m.battery=bytearray(8192)
        return m
    from bus_cart1155 import SLOT as earlier
    install(start(),earlier.read_bytes(),earlier.name)
    from check_ff12_slot1066 import mount_file,ROOT_DIR,BUF,FIL,RAM
    m=start()
    m.u.mem_write(m.sym['ff3_writing_save'],b'\1')
    assert mount_file(m,ROOT_DIR+SLOT.name,10)==0
    image=SLOT.read_bytes()
    m.u.mem_write(BUF,image)
    assert m.call('f_write',FIL,BUF,len(image),RAM+256)==0
    assert struct.unpack('<I',m.u.mem_read(RAM+256,4))[0]==len(image)
    assert m.call('f_close',FIL)==0
    m=start()
    assert load(m,0) and not m.flags and not m.writes and m.state==payload()
    return digest(m.state)

def pixels(root,key):
    with (root/(key+'-pins.txt')).open('rb') as f:
        return bytes(int(c,16) for _,_,y,x,c in map(bytes.split,f) if 8<=int(y,16)<232 and 2<=int(x,16)<258)

def verify(parts,expected=None):
    opts=dict(CARTS=CARTS,GAMES=GAMES)
    r={}
    for mode in MODES:
        old=execute(PRIOR,mode,'zrev',parts,**opts)
        hook=inspect_plans({'zrev':expected},rom('zrev').read_bytes()[524304:],explicit_alt=True) if expected else None
        new=execute(OUT,mode,'zrev',parts,**opts,inspect_frame=hook)
        r[mode]=dict(old=old,new=new)
    print(r['debug'],flush=True)
    assert r['debug']==r['release']
    return r['debug']

def pressure():
    key='zrev50'
    parts=fields(key,OUT=REF,edition=1154)
    expected=pixels(REF,key)
    # Preserve all 33 tags, colors and objects. Repeat one fine scanline
    # in each of several consecutive tiles of the uniform sky.
    assert not parts[3] and len(set(parts[1][:40]))==8
    cases={}
    for n in (5,9):
        rows=parts[1].copy()
        for i in range(n):rows[8*i+3]=rows[8*i+2]
        r=verify([parts[0],rows,*parts[2:]],expected)
        assert r['old']['error']==5 and not r['old']['plans'] and r['new']['valid'] and not r['new']['reconstructed_mismatches']
        cases[str(n)]=r
    return cases
if __name__=='__main__':
    for m in MODES:print(m,real_slot(m),flush=True)
    pressure()
