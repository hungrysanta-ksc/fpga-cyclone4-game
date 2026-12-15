# SPDX-License-Identifier: MIT
"""Verify LZ matches directly from the encoded length, retaining the exact tail."""
from build_nes_init1259 import stage as prior,build,cart,contents,sys,Path,verifier as old,BASE,Code,decode
from build_nes_pace1254 import IDLE,idle

def pack(s,budget):
    # Backward shortest path with alignment in the group of eight flags.
    # pending: the preceding literal can be paired with this one. Never
    # charge a pair across a flag byte or a back-reference.
    n=len(s)
    minimum=[[0]*8 for _ in range(n+1)]
    choices=[]
    for i in reversed(range(n)):
        items=[(1,bytes(s[i:i+1]))]
        for k in range(2,min(n-i,17)+1):
            at=s.rfind(s[i:i+k],max(i-(16 if k==2 else 4096),0),i+k-1)
            if at<0:continue
            d=i-at-1
            items.append((k,bytes([d<<4]) if k==2 else bytes([(d>>8)<<4|k-2,d&255])))
        choices.append(items)
        for j in range(8):
            minimum[i][j]=(j==0)+min(len(p)+minimum[i+k][(j+1)%8] for k,p in items)
    assert budget>=minimum[0][0]
    choices.reverse()
    # Only keep reachable prefixes within the exact remaining ROM budget.
    paths=[{} for _ in range(n+1)]
    paths[0][0,False,0]=(0,None)
    for i,items in enumerate(choices):
        for key,(cost,_) in paths[i].items():
            j,pending,used=key
            nxt=(j+1)%8
            for k,data in items:
                size=used+(j==0)+len(data)
                if size+minimum[i+k][nxt]>budget:continue
                # Relative service weights only. Mesen measures final timing.
                if k==1:work=12 if pending else 30
                else:work=80+25*((k+1)//2)
                total=cost+work+22*(j==0)
                state=nxt,k==1 and not pending and nxt!=0,size
                if state not in paths[i+k] or total<paths[i+k][state][0]:
                    paths[i+k][state]=(total,(key,k,data))
    key=min(paths[n],key=lambda q:(paths[n][q][0],q[2]))
    i=n;items=[]
    while i:
        key,k,data=paths[i][key][1]
        items.append((k,data))
        i-=k
    out=bytearray()
    for t,(k,data) in enumerate(reversed(items)):
        if not t%8:
            flag=len(out)
            out.append(0)
        if k>1:out[flag]|=1<<(t%8)
        out+=data
    return out

def verifier(end):
    # Identical flag parser, bounded pair test and exact tail fallback.
    prefix,_=old(end)
    c=Code(BASE)
    c.emit(*prefix[:0x4d])
    e,m,b=c.emit,c.absolute,c.branch
    c.labels.update(next=BASE+8,bad=BASE+0x3b,short=0x9b2f)
    assert prefix[0x4d:0x52].hex()=="bf000000e8"
    # The low nibble is already length - 2. Always compare one pair,
    # then terminate on underflow. Reset the high byte for the next
    # match (including an exact-tail match via the original decoder).
    c.long(0xbf,0);e(0xe8,0x48,0x4a,0x4a,0x4a,0x4a,0x85,5,0x68,0x29,15)
    e(0x85,6);b(0xf0,"short")
    c.long(0xbf,0);e(0xe8,0x85,4)
    c.label("source")
    e(0xc2,0x20,0x98,0x18,0xe5,4)
    m(0xc9,0x2000);b(0x90,"bad")
    e(0xda,0xaa,0x46,6);b(0x90,"pairs")
    for i in (0,1):
        if i:c.label("pairs")
        m(0xbd,0);m(0xd9,0);b(0xd0,"bad");e(0xe8,0xc8)
    e(0xe8,0xc8,0xc6,6);b(0x10,"pairs")
    e(0xfa,0xe2,0x20,0x64,7)
    c.jump("next")
    short=bytes.fromhex("a505850464054c")+c.labels["source"].to_bytes(2,"little")
    return c.finish(),short

def optimize(image,mode="edge"):
    rom=bytearray(image)
    assert mode in ("verify","edge","poll","counter-verify")
    end=0x93bc
    if mode in ("verify","edge"):
        s=decode(rom)
        packed=pack(s,0x93c0-0x80e6)
        end=0x80e6+len(packed)
        for off in (0xbe,0xd2):
            assert rom[off:off+2].hex()=="bc93"
            rom[off:off+2]=end.to_bytes(2,"little")
        rom[0xe6:0x13c0]=packed.ljust(0x13c0-0xe6,b"\xff")
        assert decode(rom)==s
    if mode!="poll":
        for pc,src,dst in zip((BASE,0x9b2f),old(0x93bc),verifier(end)):
            off=pc-0x8000
            assert rom[off:off+len(src)]==src and len(dst)<=len(src)
            rom[off:off+len(src)]=dst.ljust(len(src),b'\xff')
    if mode in ("poll","edge"):
        pos=IDLE-0x8000
        assert rom[pos:pos+len(idle())]==idle()
        # Cold, idle, no bank published. Keep the middle STOP read.
        rom[pos:pos+len(idle())]=idle().replace(bytes.fromhex("a22000"),bytes.fromhex("a23000"))
    return rom

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
