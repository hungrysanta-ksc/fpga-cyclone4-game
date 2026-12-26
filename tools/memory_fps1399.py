# SPDX-License-Identifier: MIT
"""Exercise the linked word equality helper for byte, word, and odd tails."""
from replay_fps1399 import flow,OUT,json,sys
from backdrop_fps1392 import verify
from unicorn import UC_HOOK_MEM_READ

def check(arm):
    results={}
    for mode in ('debug','release'):
        r=flow.Track(arm,mode,flow.layout(arm,mode))
        check=[]
        def read(u,access,addr,size,value,ctx):
            if 0x20007ff0<=addr<0x2000a800:
                assert any(a<=addr and addr+size<=a+n for a in (x,y)),(addr,size,x,y,n)
        r.uc.hook_add(UC_HOOK_MEM_READ,read)
        for n in (0,1,2,3,4,5,7,8,15,16,17,64,66,110,240,396,432,512,1534):
            for align in range(4):
                x=0x20008000+align
                y=0x2000a000+(3-align)
                data=bytes((i*17)&255 for i in range(n))
                if n:r.uc.mem_write(x,data);r.uc.mem_write(y,data)
                assert not r.call('different1393',[x,y,n])
                for j in set((0,n//2,n-1)) if n else ():
                    r.uc.mem_write(y+j,bytes([data[j]^1]))
                    assert r.call('different1393',[x,y,n])
                    r.uc.mem_write(y+j,data[j:j+1])
                check.append(n)
        results[mode]=len(check)
    print(results)
    (arm/'memory.json').write_text(json.dumps(results))
    verify(arm)

if __name__=='__main__':check(OUT/sys.argv[1])
