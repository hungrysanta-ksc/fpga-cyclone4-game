# SPDX-License-Identifier: MIT
"""Repeat the first captured SMB3 title (not a live third frame), then inject a D0 fault."""
from launch_nes_arm1266 import First,lab,REGS,UC_HOOK_CODE,done,ROM,Path,sys,json,zlib,crc8
from first_nes_launch1266 import source
from save_nes_menu1265 import apply

def renumber(b):
    b=bytearray(b)
    i=0
    while i<len(b):
        assert b[i+2:i+4]==b"\0\1"
        b[i+3]=2
        i+=4+(8,1,7,5,7,1,2,8)[b[i]>>5]
    assert i==len(b)
    return bytes(b)

class Experiment(First):
    def transfer(self,u,pc,size,data):
        _,ptr,dst,n=[u.reg_read(r) for r in REGS]
        tx=bytes(u.mem_read(ptr,n))
        if self.i==81 and self.index==len(self.blocks) and tx[0]==0xd0:
            assert n==8
            b=bytes((0,214,130 if self.kind=="fault" else 2))+self.token.to_bytes(2,"big")+bytes(2)
            rx=b+bytes([crc8(b[1:]) ^ int(self.kind=="crc")])
            self.d0.append(rx)
            u.mem_write(dst,rx)
            return done(u,1)
        if self.d0:
            assert len(self.d0)==2 and tx==b"\xe0"+bytes(19)
            self.e0=lab.response(2,self.i,self.ack)
            u.mem_write(dst,self.e0)
            return done(u,1)
        lab.Live.transfer(self,u,pc,size,data)
        if tx[0]==224:
            if self.i==40 and self.gen==905:
                assert self.ack[0]==1
                self.gen=906
                self.next_input()
                self.blocks=list(map(renumber,self.title))
            if self.i==80:
                assert self.ack[0]==1
                u.mem_write(dst,lab.response(10,self.i,self.ack))

def run(root,kind,edition):
    lab.STACK=0x2000fd00
    prev=root.parent/"nes-window1266"
    a=Experiment(210000,(prev if edition==1266 else root)/"obj/debug/candidate/image.elf")
    apply(a,root.parent/"nes-window1265/menu13/selection.json")
    a.invoke("nes_diag_begin")
    a.uc.mem_write(a.sym("pending"),b"\1")
    a.statuses=[0]
    a.gen=905
    a.next_input()
    a.kind=kind
    a.d0=[]
    a.title=list(source(prev/"power05/game-6.txt"))
    a.blocks=a.title
    for key in ("native_transfer165","native_service165"):
        at=a.sym(key)&~1
        a.uc.hook_add(UC_HOOK_CODE,a.transfer if key=="native_transfer165" else a.device,key,begin=at,end=at)
    a.invoke("native_frames222",zlib.crc32(ROM))
    r=bytes(a.uc.mem_read(a.ctx+1400,12))
    print("frames",a.i,a.token,a.gen,len(a.d0),r.hex(),flush=True)
    assert a.i==81 and a.writes[80][:2]==b"\x02\x05" and r[6:9]==bytes([4,21,0]),r
    assert len(a.d0)==(1 if edition==1266 else 2)
    if edition==1267:
        tail=bytes(a.uc.mem_read(a.sym("ptrcache")+7556,60))
        assert tail[:12]==b"D067"+a.d0[0] and tail[32:]==a.d0[1]+b"\2"+a.e0[1:]
        (root/(kind+".bin")).write_bytes(tail)
    return int.from_bytes(r[:4],"little"),r[4:]

if __name__=="__main__":
    root=Path(sys.argv[1])
    for kind in ("fault","crc"):
        n,baseline=run(root,kind,1266)
        m,probe=run(root,kind,1267)
        assert baseline==probe and m==n+8+20
    print("PASS both failure signatures, rejected responses never consumed")
