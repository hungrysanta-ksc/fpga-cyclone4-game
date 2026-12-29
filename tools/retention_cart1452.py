# SPDX-License-Identifier: MIT
"""Check mixed CHR invalidation with visible RAM tags, ROM controls and bank alternation."""
import json,sys
from prepare_cart1452 import BASE,ARM,OUT,MODES
import replay_fps1432 as cpu
from itertools import product

def mixed(chip,addr,width):
    source,chr_data,_=cpu.captured(1,0)
    parts=[v[:] for v in source]
    pattern=bytearray(addr+width)
    pattern[:len(chr_data)]=chr_data
    tags={397:addr>>4,418:((addr+width)>>4)-1}
    # Keep all other tags in immutable ROM, including OBJ. The two most
    # common visible BG tiles become the first and last writable tiles.
    for key,tag in tags.items():
        pattern[tag*16:tag*16+16]=pattern[key*16:key*16+16]
    parts[0]=[(v&0xc000)|tags.get(v&16383,v&16383) for v in parts[0]]
    frames=[]
    for op in [None,None,397,None,418,397,None,None]:
        if op:
            n=tags[op]*16
            for k in range(n,n+16):pattern[k]^=0x55
        frames.append((parts,bytes(pattern),None))
    result={}
    for root in [BASE,ARM]:
        for mode in MODES:
            trial=cpu.Trial(root,mode,cpu.layout(root,mode))
            counts=[]
            r=cpu.play(trial,chip,frames,False,dirty_pages=[255]*len(frames),uploads=counts)
            evidence=dict(uploads=counts,sha256=r['pixels_sha256'])
            assert result.setdefault(root.name,evidence)==evidence
    old,new=result.values()
    assert old['sha256']==new['sha256'] and sum(new['uploads'])<sum(old['uploads'])
    assert min(new['uploads'][2:])>=2
    print(hex(chip),old['uploads'],new['uploads'],flush=True)
    return result

def enable():
    for phase in range(16):
        for reset,fault,blocked,b,e,s,d,stop,terminal in product(range(2),repeat=9):
            begin,end,start,data=(v and not blocked for v in (b,e,s,d))
            a=phase in (0,4,1,7,8)
            old_stop=stop and not (begin or end or start) and a
            old_begin=begin and not (end or start or stop or data) and phase in (0,4)
            old_inc=phase==8 and terminal and not (stop or begin or end or start)
            old=reset or (not fault and (old_stop or old_begin or old_inc))
            new_begin=not blocked and b and not (e or s or stop or d) and phase in (0,4)
            new_enable=(blocked or not (b or s or e)) and ((stop and a) or (phase==8 and terminal))
            new=reset or (not fault and (new_enable or new_begin))
            assert old==new and old_begin==new_begin
    return 8192

if __name__=='__main__':
    result=dict(count_enable=enable(),m191=mixed(0x87,0x20000,2048),sh2u=mixed(0x8e,0x3b000,4096))
    (OUT/'retention.json').write_text(json.dumps(result,indent=2))
