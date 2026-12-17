# SPDX-License-Identifier: MIT
"""Drive a synthetic 160-row prefix followed by the 203-byte first-title variant."""
from test_nes_reject1267 import First,lab,REGS,UC_HOOK_CODE,done,ROM,Path,sys,zlib,crc8,source,renumber,apply
from test_nes_empty1269 import records

def warm(path):
    rows=[r for r in (int(l.split()[-1],16) for l in path.read_text().splitlines() if l.startswith("R "))
          if r>>64&8191==0x1907 and r>>93==7]
    def wire(r):
        size=(8,1,7,5,7,1,2,8)[r>>93]
        return ((r>>93<<13)+(r>>64&8191)).to_bytes(2,"big")+b"\0\3"+r.to_bytes(12,"big")[-size:]
    prefix=bytes.fromhex("e00000032237000000000000")+b"".join(
        wire((r&~(8191<<64))|((264+i*8)<<64)) for i,r in enumerate(rows[:20]))
    tail=b"".join(wire(int(r,16)) for r in records(path))
    assert len(prefix)==252 and len(tail)==203
    return [prefix,tail,b"pending",b"commit"]

class Experiment(First):
    def transfer(self,u,pc,size,data):
        _,ptr,dst,n=[u.reg_read(r) for r in REGS]
        tx=bytes(u.mem_read(ptr,n))
        def respond(b):
            assert len(b)==n
            u.mem_write(dst,b)
            return done(u,1)
        if self.d0:
            if len(self.d0)==1:
                assert tx[0]==0xd0
                b=self.status()
            elif len(self.d0)==2:
                assert tx==b"\xe0"+bytes(19)
                b=lab.response(16)
            else:
                assert len(self.d0)==3 and tx==b"\x73"+bytes(7)
                b=bytes.fromhex("00 e6 03 a9 00 e2 a1 03")
            self.d0.append(b)
            return respond(b)
        if self.i==81 and self.gen==907 and self.token==33 and tx[0]==0xd0:
            self.polls+=1
        if self.i==81 and self.gen==907 and self.token==33 and tx[0]==self.where and (tx[0]==0xd2 or self.polls==self.poll):
            b=bytearray(self.status())
            if self.kind=="fault":b[2]|=128
            b[7]=crc8(b[1:7]) ^ int(self.kind=="crc")
            self.d0.append(bytes(b))
            return respond(bytes(b))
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

            if self.i==81 and self.gen==906:
                self.gen=907
                self.next_input()
                self.blocks=warm(self.path)

def run(root,kind,where,poll):
    lab.STACK=0x2000fd00
    prev=root.parent/"nes-window1266"
    a=Experiment(210000,root/"obj/debug/candidate/image.elf")
    apply(a,root.parent/"nes-window1265/menu13/selection.json")
    # TIM2 IRQ disabled in this fault fixture. ARM spins through guard instead of WFI.
    a.uc.mem_map(0x40000000,4096)
    a.invoke("nes_diag_begin")
    a.uc.mem_write(a.sym("pending"),b"\1")
    a.statuses=[0]
    a.gen=905
    a.next_input()
    a.kind=kind
    a.polls=0
    a.poll=poll
    a.where=where
    a.path=prev/"power05/game-6.txt"
    a.d0=[]
    a.title=list(source(prev/"power05/game-6.txt"))
    a.blocks=a.title
    for key in ("native_transfer165","native_service165"):
        at=a.sym(key)&~1
        a.uc.hook_add(UC_HOOK_CODE,a.transfer if key=="native_transfer165" else a.device,key,begin=at,end=at)
    a.invoke("native_frames222",zlib.crc32(ROM))
    r=bytes(a.uc.mem_read(a.ctx+1400,12))
    print("frames",a.i,a.token,a.gen,len(a.d0),r.hex(),flush=True)
    assert a.i==81 and a.writes[80][:2]==b"\x02\x05" and r[6:9]==bytes([4,24 if where==210 else 27 if poll==1 else 21,0]),r
    tail=bytes(a.uc.mem_read(a.sym("ptrcache")+7556,60))
    assert len(a.d0)==4 and tail[:5]==b"T270"+r[7:8]
    assert tail[5:12]==a.d0[0][1:] and tail[20:54]==b"".join(t[1:] for t in a.d0[1:])+b"\3"
    assert tail[12:14]==b"\3\0"
    (root/f"{kind}-{r[7]}.bin").write_bytes(tail)

if __name__=="__main__":
    for where,poll in ((210,0),(208,1),(208,2)):
        for kind in ("fault","crc"):run(Path(sys.argv[1]),kind,where,poll)
