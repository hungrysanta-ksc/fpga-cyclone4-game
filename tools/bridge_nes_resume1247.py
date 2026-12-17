# SPDX-License-Identifier: MIT
"""Migrate the two verified cold WRAM banks into the static direct receiver.
This prototype requires a board-supplied resume permit. Never infer it
from a queue retirement alone. Byte offsets below are in VRAM bytes.
"""
from measure_nes_port1165 import Code
from build_nes_resident1245 import program,cart,contents
from pathlib import Path

ENTRY=0xa000+len(program()[0])

def bridge():
    c=Code(ENTRY)
    m=c.absolute
    # Hook replaces LDA $6000 / AND #1 in the decompressed legacy code.
    c.long(0xaf,0x41040d)
    c.emit(0xc9,0xa7)
    c.branch(0xd0,"poll")
    m(0xad,0x6001)
    c.branch(0x30,"poll")
    c.emit(0xc2,0x20)
    m(0xad,0x1248)
    m(0xc9,2)
    c.branch(0xd0,"narrow")
    m(0xad,0x124a)
    c.branch(0xf0,"restore")
    c.label("narrow")
    c.emit(0xe2,0x20)
    c.label("poll")
    m(0xad,0x6000)
    c.emit(0x29,1,0x6b)
    c.label("restore")
    c.emit(0xe2,0x20)
    c.store(0x2100,128)
    m(0x9c,0x420c)
    m(0x8d,0x2115)
    c.store(0x4304,0x7f)
    c.emit(0xc2,0x30)
    m(0xa9,0x1801);m(0x8d,0x4300);m(0xa2,1)
    # Both legacy BG areas overlap the new copies. Move all CHR before MVN.
    for src,dst,n in [(0,0x4000,2048),(0x8000,0,2048),
                      (0x4000,0xd000,1024),(0xc000,0x9000,1024),
                      (0x5000,0xc000,4096),(0xd000,0x8000,4096)]:
        for reg,value in ((0x2116,dst//2),(0x4302,src),(0x4305,n)):
            if reg==0x4305 and n!=4096:
                m(0xad,(0x1010 if src&0x8000 else 0x1bf0)+(2 if src&0x4000 else 0))
            else:m(0xa9,value)
            m(0x8d,reg)
        m(0x8e,0x420b)  # MDMAEN=1, HDMAEN=0
    c.emit(0x8b)
    for src,dst in [(0x5000,0x1000),(0xd000,0),(0,0x2000)]:
        m(0xa2,src);m(0xa0,dst);m(0xa9,8191 if src==0 else 4095)
        c.emit(0x54,0x7f,0x7f)
    c.emit(0xab,0xe2,0x20)
    c.long(0xaf,0x41040d)
    c.emit(0xc9,0xa7)
    c.branch(0xd0,"abort")
    m(0xad,0x6001)
    c.branch(0x30,"abort")
    c.label("vblank")
    m(0x2c,0x4212)
    c.branch(0x10,"vblank")
    c.store(0x2107,0x40)
    m(0x4c,0xa000)
    c.label("abort")
    m(0x4c,0x9b00)
    # Preserve the first validated tile extents, not unused WRAM.
    m(0xad,0x1248)
    c.branch(0xd0,"saved")
    for i in (0,2):
        m(0xad,0x1000+i);m(0x8d,0x1bf0+i)
    c.label("saved")
    m(0xad,0x1020);m(0x8d,0x1022);c.emit(0x6b)
    return bytes(c.finish())


def decode(b):
    pos=0xe6;s=bytearray()
    while pos<(b[0xbe]+b[0xbf]*256-32768):
        f=b[pos];pos+=1
        for i in range(8):
            if pos>=(b[0xbe]+b[0xbf]*256-32768):break
            q=b[pos];pos+=1
            if f>>i&1:
                if q&15:
                    n=(q&15)+2;d=((q>>4)*256+b[pos]+1);pos+=1
                else:n=2;d=(q>>4)+1
                for _ in range(n):s.append(s[-d])
            else:s.append(q)
    return s

def pack(s):
    # Exact shortest byte stream, including flags. Displacements encode d-1.
    n=len(s)
    path=[[None]*8 for _ in s]+[[(0,b'',0)]*8]
    for i in reversed(range(n)):
        choices=[(1,s[i:i+1])]
        for k in range(2,min(n-i,17)+1):
            at=s.rfind(s[i:i+k],max(i-(16 if k==2 else 4096),0),i+k-1)
            if at<0:continue
            d=i-at-1
            choices.append((k,bytes([d<<4]) if k==2 else bytes([(d>>8)<<4|k-2,d&255])))
        for j in range(8):
            path[i][j]=min((int(j==0)+len(p)+path[i+k][(j+1)%8][0],p,k) for k,p in choices)
    out=bytearray()
    i=j=0
    while i<n:
        if j==0:
            flag=len(out)
            out.append(0)
        size,p,k=path[i][j]
        if k>1:out[flag]|=1<<j
        out+=p
        i+=k
        j=(j+1)%8
    return out

def install(rom):
    code=bridge()
    off=ENTRY-0x8000
    assert off+len(code)<=0x2800 and set(rom[off:0x2800])=={255}
    b=bytearray(rom)
    s=decode(b)
    assert len(s)==6836 and s[0x19c:0x1a1]==bytes.fromhex("ad00602901")
    s[0x19c:0x1a1]=bytes([0x22,ENTRY&255,ENTRY>>8,0,0xea])
    assert s[0x717:0x71d]==bytes.fromhex("ad20108d2210")
    capture=ENTRY+len(code)-24
    assert code[-24:-21]==bytes.fromhex("ad4812")
    s[0x717:0x71d]=bytes([0x22,capture&255,capture>>8,0,0xea,0xea])
    packed=pack(s)
    end=0xe6+len(packed)
    assert end<=0x13c0
    b[0xe6:end]=packed
    for at in (0xbe,0xd2):
        assert b[at:at+2]==bytes.fromhex("a393")
        b[at:at+2]=(0x8000+end).to_bytes(2,'little')
    assert decode(b)==s
    b[off:off+len(code)]=code
    # X has completed the list. Load the HDMA pointer and bank while
    # waiting for the OAM beam window, keeping both status checks.
    start=b.index(bytes.fromhex("ad3f21ad3721ad3d21c9e190f3c9f3"),0x2000)
    tail=b.index(bytes.fromhex("c220a5ae8d2243e220a9048d0c42a646a448"),start)
    limit=b.index(bytes.fromhex("4c72a0e220a9018d6b60"),tail)+3
    assert b[start-2:start]==bytes.fromhex("d0dd")
    # Only local beam loops and absolute jumps inside the relocated span.
    b[start:limit]=(bytes.fromhex("a6aea448")+b[start:tail]+
                    bytes.fromhex("8e2243a9048d0c42a646")+b[tail+18:limit]+bytes([255])*4)
    return b


if __name__=="__main__":
    import sys
    b=Path(sys.argv[1])
    src=contents(b)
    code=install(cart(src))
    raw=code[:0x13c0]+src[0x13c0:0x1c00]+code[0x2000:0x2800]
    assert cart(raw)==code
    (b/"sink-program.hex").write_bytes(("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024))).encode())
