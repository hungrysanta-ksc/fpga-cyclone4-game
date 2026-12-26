# SPDX-License-Identifier: MIT
"""Test the actual ROM observation callback against held and stalled counters."""
from prepare_fps1405 import OUT
from replay_fps1405 import flow
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1
import json
def crc(buf):
    a=0
    for v in buf:
        a^=v
        for i in range(8):
            a=((a<<1)^(7 if a&128 else 0))&255
    return a

def check(root,mode):
    s=flow.Track(root,mode,flow.layout(root,mode))
    sym=s.symbols
    def put(k,x):s.uc.mem_write(sym[k],bytes([x]))
    def get(k):return s.uc.mem_read(sym[k],1)[0]
    def stub(key,callback):
        def invoke(u,pc,size,user):
            u.reg_write(UC_ARM_REG_R0,int(callback(u))&0xffffffff)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        addr=sym[key]&~1
        s.uc.hook_add(UC_HOOK_CODE,invoke,begin=addr,end=addr)
    import struct
    U=lambda i:struct.pack('<I',i)
    stub('nes_cf86_check094',lambda u:1)
    stub('screen146',lambda u:256)
    seen=[]
    def sample(u):
        seen.append(n)
        u.mem_write(u.reg_read(UC_ARM_REG_R1),U(n))
        return 1
    stub('observe136',sample)
    addr=sym['nes_run136']
    results={}
    for name,values in [('early',[0,0,57,212]),('held',[0,0,0,0]),('stall',[0,0,57,57]),
                        ('live',[24,95,245,302]),('reverse',[0,0,99,1])]:
        s.uc.mem_write(addr,bytes(44))
        put('native_first165',1)
        seen.clear()
        for tick in range(16):
            n=values[tick//5]
            s.uc.mem_write(sym['ticks'],U(tick))
            assert s.call('native_service165',[0])
        assert seen==values,seen
        first,last=struct.unpack('<II',s.uc.mem_read(addr,8))
        fault=2 if not first or last<=first else 0
        assert fault==(0 if name=='live' or name=='early' and root.name!='phase' else 2),(name,first,last)
        results[name]=[first,last,fault]
    assert '!nes_run136.first||nes_run136.last<=nes_run136.first' in (root/mode/'link/src/nes_run136.inc').read_text()
    return results
if __name__=='__main__':
    from prepare_fps1405 import PREVIOUS,sys
    root=OUT/sys.argv[1]
    d={r.name:{m:check(r,m) for m in ['debug','release']} for r in (PREVIOUS,root)}
    print(d)
    (root/'observer.json').write_text(json.dumps(d,indent=2))
