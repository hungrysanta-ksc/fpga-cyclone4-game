# SPDX-License-Identifier: MIT
"""Rebuild each alternating map from the actual E1 stream, including a reveal."""
import json,struct,sys
from hashlib import sha256
from copy import deepcopy
from reveal_fps1412 import parts,ref,OUT,groups as sequences
from verify_fps1371 import V,decode

def capture(arm,mode,values):
    layout=ref.layout(arm,mode)
    a=ref.Replay(arm,mode,layout)
    a.restart([ref.blocks(x,generation=i) for i,x in enumerate(values,1)])
    v=layout['nes_native_video165']
    def get(field,n):return bytes(a.uc.mem_read(V+v[field],n))
    banks=[bytearray([0xaa]*4096),bytearray([0x55]*4096)]
    history=[{},{}]
    result=[]
    for g,fields in enumerate(values,1):
        p=len(a.trace)
        assert a.play_frame(g) and a.peer.active_gen==g and a.peer.sent==a.peer.retired
        trace=a.trace[p:]
        bank=banks[(g-1)%2]
        writes=set()
        for b in trace:
            if b[0]!=225 or b[2]!=2:continue
            assert b[1] in (2,4,5) and int.from_bytes(b[9:11],'little')==g
            offset,n,expanded=struct.unpack_from('<HHH',b,11)
            data=b[17:-2]
            assert n==len(data)
            if b[1]!=2:
                assert n==2 and expanded%2==0
                data=data*(expanded//2)
            else:assert not expanded
            end=offset+len(data)
            assert end<=4096 and writes.isdisjoint(range(offset,end))
            writes.update(range(offset,end))
            bank[offset:end]=data
        assert bank==get('map',4096),(mode,g,len(writes))
        h,vv=[struct.unpack('<224H',get(x,448)) for x in ('hofs','vofs')]
        y=[(i+scroll+1)&255 for i,scroll in enumerate(vv)]
        # Validate every scanline selected by the HDMA run lengths.
        raw=get('hdma',int.from_bytes(get('hdma_size',2),'little'))
        assert raw[-1]==0 and len(raw)%5==1
        scroll=[]
        for count,x0,y0 in struct.iter_unpack('<BHH',raw[:-1]):
            assert 1<=count<=127
            scroll.extend([(x0,y0)]*count)
        assert scroll==list(zip(h,vv))
        hidden=not any(h) and all(j>>3==31 for j in y)
        if hidden:
            assert not any(bank[31*64:32*64]) and not get('patch_count',1)[0]
            assert not fields[2] and len(set(fields[5][:16]))==1
            assert not fields[7] or set(fields[7])=={fields[5][0]}
        slots=decode(trace)
        resident=history[(g-1)%2]
        resident.update(slots)
        digest=sha256(get('oam',544)+get('cgram',512))
        digest.update(repr(sorted((k,v) for k,v in resident.items() if k[0])).encode())
        def resolve(word):
            rec,tags=resident[(0,word&1023)]
            idx=1 if rec[0]&128 else 2
            assert (rec[0]&3)==2 or int.from_bytes(rec[idx:idx+2],'little')==word&1023
            return (word>>10,rec[:idx]+rec[idx+2:],tags)
        if hidden:
            assert resident[0,0][0][0]&3==2
        if not hidden:
            # Different off-screen words may be inherited, but every visible
            # map entry on each line must be identical to the control.
            digest.update(raw)
            for x0,r in zip(h,y):
                for j in range(32+bool(x0&7)):
                    col=((x0>>3)+j)&63
                    off=2*((col>>5)*1024+(r>>3)*32+(col&31))
                    digest.update(repr(resolve(int.from_bytes(bank[off:off+2],'little'))).encode())
        result.append(dict(frame=g,hidden=hidden,map_bytes=len(writes),digest=digest.hexdigest(),
                           bg=sum(not k[0] for k in slots),tiles=sha256(repr(sorted(slots.items())).encode()).hexdigest()))
    return result

def test(trial):
    groups={}
    for k,c in [('u849','u844'),('u1583','u1579')]:
        frame=parts(k)
        old=parts(c)
        values=[old,old,frame,frame]
        # A single nonuniform background entry, including the final byte
        # and each subpalette boundary, must select ordinary map planning.
        for i in (1,3,7,11,15):
            reveal=deepcopy(frame)
            reveal[5][i]=0x21
            values.extend((reveal,reveal))
        values.extend((frame,frame,old,old))
        a=capture(OUT/'prior11','debug',values)
        b=capture(OUT/trial,'debug',values)
        assert b==capture(OUT/trial,'release',values)
        assert [q['frame'] for q in b if q['hidden']]==[3,4,15,16]
        for x,y in zip(a,b):
            assert x['hidden']==y['hidden']
            if y['hidden']:assert y['bg']<=1
            if not y['hidden']:assert x['digest']==y['digest'],(k,x,y)
        print(k,len(values),[v['map_bytes'] for v in b],flush=True)
        groups[k]=b
    for end,seq in sequences.items():
        values=[parts('u'+str(i)) for i in seq]
        a=capture(OUT/'prior11','debug',values)
        b=capture(OUT/trial,'debug',values)
        assert b==capture(OUT/trial,'release',values)
        if end in (863,1599):assert [q['frame'] for q in b if q['hidden']]==[3,4,5]
        for x,y in zip(a,b,strict=True):
            assert x['hidden']==y['hidden']
            if y['hidden']:assert y['bg']<=1
            if not y['hidden']:assert x['digest']==y['digest']
        groups['return'+str(end)]=b
        print(end,[(x['map_bytes'],y['map_bytes']) for x,y in zip(a,b)],flush=True)
    (OUT/trial/'guard.json').write_text(json.dumps(groups,indent=2))

if __name__=='__main__':test(sys.argv[1])
