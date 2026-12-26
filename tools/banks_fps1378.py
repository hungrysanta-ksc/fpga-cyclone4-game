# SPDX-License-Identifier: MIT
"""Compare visible BG cells by descriptor and pattern contents, not by slot number."""
from verify_fps1373 import *
from hashlib import sha256

def compare_bank(root,mode,keys,masks,*,active_only=False):
    l=layout(root,mode)
    t=Replay(root,mode,l)
    t.restart(make(keys,masks))
    banks=[{},{}]
    v=l['nes_native_video165']
    def get(name,n):return bytes(t.uc.mem_read(V+v[name],n))
    for i,k in enumerate(keys):
        pos=len(t.trace)
        assert t.play_frame(i+1) and t.peer.active_gen==i+1 and t.peer.sent==t.peer.retired
        tr=t.trace[pos:]
        changes=decode(tr)
        ram=pattern(k)
        bank=banks[i%2]
        for (kind,slot),(op,tags) in changes.items():
            low=1 if op[0]&128 else 2
            desc=op[:low]+op[low+2:]
            raw=b''.join(ram[x*16:x*16+16] for x in tags if x<256)
            bank[kind,slot]=sha256(desc+raw).digest()
        m=struct.unpack('<2048H',get('map',4096))
        # CGRAM 64..127 is used exclusively by raw mode. A folded
        # raw line now samples slot zero. Compare the normal rows by
        # pattern/slot, and verify the uniform line independently.
        cg=get('cgram',512)
        ref=sha256(get('oam',544)+cg[:128]+cg[256:])
        parts=part(k)
        count=get('patch_count',1)[0]
        assert count*256==len(parts[7]) or (not count and len(parts[7])==256)
        for y,(x0,y0) in enumerate(zip(struct.unpack('<224H',get('hofs',448)),struct.unpack('<224H',get('vofs',448)))):
            r=((y+y0+1)&255)
            if parts[4][y]&(1<<49):
                assert set(parts[7])=={parts[5][0]}
                if not count:
                    assert x0==0 and not any(m[32*(r>>3):32*((r>>3)+1)])
                ref.update(bytes(parts[7]))
                continue
            ref.update(bytes([x0&7,r&7]))
            for j in range(32+bool(x0&7)):
                c=((x0>>3)+j)&63
                cell=m[(c>>5)*1024+(r>>3)*32+(c&31)]
                ref.update(bytes([cell>>10]))
                ref.update(bank[0,cell&1023])
        limit=int.from_bytes(get('obj_count',2),'little')
        slots=range(limit)
        if active_only:
            # obj_count is one past the highest allocated slot. Stable slots
            # leave holes, so require every actual OAM reference, in order.
            n=get('objects',1)[0]
            assert n<=128
            slots=get('oam',544)[2:4*n:4]
            assert len(slots)==n and all(slot<limit for slot in slots)
        for slot in slots:
            ref.update(bank[1,slot])
        yield dict(patches=count,objects=get("objects",1)[0],scene=k,visible=ref.hexdigest(),tile_bytes=sum(32 if kind else 16 for kind,_ in changes),
                   output_wire_bytes=sum(map(len,tr)),obj=sum(kind for kind,_ in changes))
