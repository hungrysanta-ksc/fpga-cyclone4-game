# SPDX-License-Identifier: MIT
"""Run the linked ARM through two full title frames and repeated warm prefixes."""
from test_nes_trace1270 import Experiment,lab,REGS,UC_HOOK_CODE,done,ROM,Path,sys,zlib,crc8,source,apply,warm
from unicorn import UC_HOOK_MEM_READ
import json

def repeat(path,g):
    prefix,tail,_,_=warm(path)
    src=list(source(path))
    # Lower the two end record totals by the absent 29 x 33 map cells.
    def renumber(b):
        b=bytearray(b)
        i=0
        while i<len(b):
            tag=int.from_bytes(b[i:i+2],"big")
            b[i+2:i+4]=g.to_bytes(2,"big")
            if tag==0xe001:b[i+8:i+10]=(736).to_bytes(2,"big")
            i+=4+(8,1,7,5,7,1,2,8)[tag>>13]
        assert i==len(b)
        return bytes(b)
    assert src[-2][-12:-10]==b"\xe0\1"
    return list(map(renumber,(prefix,tail,src[-2],src[-1])))

class Enough(Exception):pass

class Title(Experiment):
    def status(self):
        if self.fault72=="empty" and self.gen==915 and self.index==1 and self.polls11<2:
            b=bytes([214,2])+self.token.to_bytes(2,"big")+bytes(2)
            return b"\0"+b+bytes([crc8(b)])
        return super().status()

    def device(self,u,pc,size,name):
        if name=="nes_native165_bulk":
            _,ptr,dst,n=(u.reg_read(r) for r in REGS)
            assert n==3 and u.mem_read(ptr,1)==b'\x7a'
            self.wire+=n*256
            u.mem_write(dst,b"\0\0\xff")
            return done(u,1)
        super().device(u,pc,size,name)

    def next_input(self):
        self.index=0;self.prepared=False;self.retired=True

    def clock(self,u,access,addr,size,value,data):
        # Include CPU work and serialized SPI bytes in DWT intervals.
        if self.late:
            self.extra+=self.delay
            self.late=False
        u.mem_write(addr,((self.elapsed()+self.extra)&0xffffffff).to_bytes(4,"little"))
        if self.arm_late:
            if self.delay<0:
                last=self.sym("native_observed165")
                ticks=int.from_bytes(u.mem_read(self.sym("ticks"),4),"little")
                u.mem_write(last,((ticks-5)&0xffffffff).to_bytes(4,"little"))
            else:self.late=True
            self.arm_late=False

    def transfer(self,u,pc,size,data):
        _,ptr,dst,n=[u.reg_read(r) for r in REGS]
        op=u.mem_read(ptr,1)[0]
        if self.gen>=907 and self.index==4 and op==208:
            assert self.token==32+4*(self.gen-906)
            if self.gen==self.end_at:raise Enough
            self.gen+=1
            self.next_input()
            self.blocks=repeat(self.path,self.gen-904)
        if self.gen==self.end_at and op==209:raise Enough
        self.wire+=256*n
        super().transfer(u,pc,size,data)
        if self.gen==907 and self.index==0 and self.i==81 and len(self.blocks[2])==7:
            self.blocks=repeat(self.path,3)
        if self.gen>=907:
            self.ops.append((self.gen-904,self.index,op,self.token))
        if (self.gen==915 or self.fault72=='repeat' and self.gen>=908) and self.index==1 and op==208 and not self.d0:
            self.polls11+=1
            if self.last_late!=self.gen:
                self.last_late=self.gen
                self.arm_late=True
            elif self.polls11==2 and self.fault72 in ("token","fault","crc"):
                b=bytearray(u.mem_read(dst,8))
                if self.fault72=="token":b[4]^=1
                elif self.fault72=="fault":b[2]|=128
                b[7]=crc8(b[1:7])^int(self.fault72=="crc")
                u.mem_write(dst,bytes(b))
                self.d0.append(bytes(b))

def run(root,elf,offset,delay,fault=""):
    lab.STACK=0x2000fd00
    a=Title(offset,elf)
    apply(a,root.parent/"nes-window1265/ui6/selection.json")
    a.uc.mem_map(0x40000000,4096)
    a.invoke("nes_diag_begin")
    a.uc.mem_write(a.sym("pending"),b"\1")
    a.fault72=fault
    a.statuses=[0]
    a.gen=905
    a.end_at=974 if fault=='repeat' else 917
    a.last_late=0
    a.next_input()
    a.path=root.parent/"nes-window1266/power05/game-6.txt"
    a.d0=[];a.where=0;a.polls=0
    a.delay=delay;a.fault72=fault;a.arm_late=a.late=False;a.extra=a.polls11=0;a.ops=[]
    a.title=list(source(a.path));a.blocks=a.title
    for key in ("native_transfer165","native_service165"):
        at=a.sym(key)&~1
        a.uc.hook_add(UC_HOOK_CODE,a.transfer if key=="native_transfer165" else a.device,key,begin=at,end=at)
    a.uc.hook_add(UC_HOOK_MEM_READ,a.clock,begin=0xe0001004,end=0xe0001007)
    try:a.invoke("native_frames222",zlib.crc32(ROM))
    except Enough:pass
    r=bytes(a.uc.mem_read(a.ctx+1400,12))
    print(elf.parent.parent.name,offset,delay,fault,a.i,a.gen,a.token,r.hex(),a.ops[-6:],flush=True)
    marker=bytes(a.uc.mem_read(a.sym("ptrcache")+7556,14)) if "ptrcache" in a.symbols else b""
    print("record",marker.hex(),"observers",[x[:2] for x in a.observations if x[0]>=88],flush=True)
    return dict(marker=marker.hex(),serial=a.i,observers=[x[:2] for x in a.observations if x[0]>=88],offset=offset,delay=delay,fault=fault,gen=int.from_bytes(r[4:6],"little"),rt=r[6],rx=r[7],op=a.ops[-6:],polls=a.polls11)

if __name__=="__main__":
    result=run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),*sys.argv[5:6])
    if len(sys.argv)>6:Path(sys.argv[6]).write_text(json.dumps(result))
