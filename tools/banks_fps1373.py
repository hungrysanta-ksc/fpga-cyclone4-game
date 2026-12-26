# SPDX-License-Identifier: MIT
"""Compare visible BG cells by descriptor and pattern contents, not by slot number."""
from verify_fps1373 import *
from hashlib import sha256

def compare_bank(root,mode,keys,masks):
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
        ref=sha256(get('oam',544)+get('cgram',512))
        for y,(x0,y0) in enumerate(zip(struct.unpack('<224H',get('hofs',448)),struct.unpack('<224H',get('vofs',448)))):
            r=((y+y0+1)&255)
            ref.update(bytes([x0&7,r&7]))
            for j in range(32+bool(x0&7)):
                c=((x0>>3)+j)&63
                cell=m[(c>>5)*1024+(r>>3)*32+(c&31)]
                ref.update(bytes([cell>>10]))
                ref.update(bank[0,cell&1023])
        for slot in range(int.from_bytes(get('obj_count',2),'little')):
            ref.update(bank[1,slot])
        yield dict(scene=k,visible=ref.hexdigest(),tile_bytes=sum(32 if kind else 16 for kind,_ in changes),
                   output_wire_bytes=sum(map(len,tr)),obj=sum(kind for kind,_ in changes))

def test(root):
    r={}
    for label,(keys,masks) in cases.items():
        a=list(compare_bank(BASE,'debug',keys,[255 if x else 0 for x in masks]))
        b=list(compare_bank(root,'debug',keys,masks))
        c=list(compare_bank(root,'release',keys,masks))
        full=list(compare_bank(root,'debug',keys,[255]*len(keys)))
        assert b==c
        for x,y,z in zip(a,b,full):
            assert x['visible']==y['visible']==z['visible'],(label,x,y,z)
        r[label]=dict(before=a,after=b,full=full)
        print(label,[(x[-1]['tile_bytes'],x[-1]['output_wire_bytes']) for x in (a,b,full)],flush=True)
    for mode in ('debug','release'):assert guards(root,mode)
    (root/'banks.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':test(OUT/sys.argv[1])
