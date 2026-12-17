# SPDX-License-Identifier: MIT
"""Compare payload sampling order and GPIO clock writes in two final ARM links."""
from pins_nes_card1255 import Pins,lab,DATA,Path,json,sys
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ

class Edges(Pins):
    def __init__(self,elf):
        super().__init__(66,0,elf=elf)
        self.edges=[]
        self.instructions=0
        self.barriers=[]
        self.nops=[]
        self.uc.hook_add(UC_HOOK_CODE,self.one)
        self.uc.hook_add(UC_HOOK_MEM_WRITE,self.clock,begin=DATA+8,end=DATA+8)
        self.uc.hook_add(UC_HOOK_MEM_READ,self.read,begin=DATA,end=DATA)
    def one(self,u,pc,size,data):
        self.instructions+=1
        if self.edges:
            opcode=bytes(u.mem_read(pc,size))
            if opcode==b"\xbf\xf3\x4f\x8f":self.barriers.append(self.instructions)
            if opcode==b"\x00\xbf":self.nops.append(self.instructions)
    def clock(self,u,access,addr,size,value,data):
        if value&0x10001000:self.edges.append((value,self.instructions))
    def read(self,u,access,addr,size,value,data):
        self.edges.append((0,self.instructions))
    def invoke(self,name,*args):
        if name=="disk_read":self.start=self.instructions
        result=super().invoke(name,*args)
        if name=="disk_read":self.end=self.instructions
        return result
    def audit(self):
        self.check()
        start=next(i for i,(v,t) in enumerate(self.edges) if v==0)
        wave=self.edges[start:start+1040*3]
        assert [v for v,_ in wave]==[0,1<<28,1<<12]*1040
        assert all(x[1]<y[1] for x,y in zip(wave,wave[1:]))
        # Each low and high clock write must still be followed by DSB and NOP.
        barriers=set(self.barriers)
        nops=set(self.nops)
        assert all(t+1 in barriers and t+2 in nops for v,t in wave if v)
        samples=[t for v,t in wave if not v]
        parts=[self.start,samples[0],samples[1024],samples[-1],self.end]
        return dict(begin_to_end=parts[-1]-parts[0],parts=[b-a for a,b in zip(parts,parts[1:])],
                    pulses=len(samples),barrier_nop_pairs=2*len(samples),min_sample_gap=min(b-a for a,b in zip(samples,samples[1:])))

def run(root):
    lab.STACK=0x2000fd00
    rows=[Edges(d/"link01/candidate/image.elf").audit() for d in (root.parent/"nes-window1255",root)]
    print(rows)
    (root/"edges.json").write_text(json.dumps(rows))

if __name__=="__main__":run(Path(sys.argv[1]))
