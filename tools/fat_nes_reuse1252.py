# SPDX-License-Identifier: MIT
"""Partition disk_read by file sector and replay all four full updates in one RUN."""
import json,sys
from collections import Counter
from fat_nes_overlap1251 import Session,REGS,lab,ROM,ROOT as OLD,trial
from test_nes_runtime1246 import emit
from types import SimpleNamespace

ROOT=OLD.parent/"nes-window1252"
LINK="link06"

def split(rows):
    # FAT16 fixture from volume(): selected.nes starts on cluster 3, stride 2.
    counts=Counter()
    seen=set()
    for _,s,n,_ in rows:
        assert n==1
        if s==0:key="boot"
        elif 1<=s<=32:key="fat"
        elif 33<=s<65:key="directory"
        else:
            assert s>=66 and not (s-66)%2
            page=(s-66)//2
            assert page*512<len(ROM)
            # Classify by the first f_read that needs a sector. CHR starts
            # 16 bytes into the last sector touched by the PRG scan.
            key="header" if not page else "prg" if page<=ROM[4]*32 else "chr"
        if s in seen:counts["repeated"]+=1
        seen.add(s)
        counts[key]+=1
    return dict(counts,calls=len(rows),distinct=len(seen))

class Trace(Session):
    def __init__(self,elf):
        super().__init__(elf)
        self.spans=[]
        self.phases={}
        self.inputs=[]
        self.reads_at=[]
    def device(self,u,pc,size,name):
        if name=="f_read" and self.i==100:
            fp,_,n,_=[u.reg_read(r) for r in REGS]
            self.reads_at.append([int.from_bytes(u.mem_read(fp+8,4),"little"),n])
        super().device(u,pc,size,name)
    def transfer(self,u,pc,size,data):
        _,ptr,_,n=(u.reg_read(r) for r in REGS)
        op=u.mem_read(ptr,1)[0]
        if op in (208,209,210,211):
            self.inputs.append([self.i,op,n,self.insns])
        if op==225 and self.i<198:
            span=self.insns-self.ends[-1]
            if self.i in (0,50,100,149):
                self.phases[self.i]=split([x for x in self.sectors if x[0]==self.i])
            self.spans.append([n,span])
        super().transfer(u,pc,size,data)

def run(key,elf,dest):
    lab.STACK=0x2000fd00
    a=Trace(elf)
    a.base_reply=lab.response
    lab.response=a.reply
    try:result=a.exercise()
    finally:lab.response=a.base_reply
    result.update(reads=a.phases,logical_reads=len(a.reads_at))
    (dest/f"{key}-io.json").write_text(json.dumps([a.reads_at,a.sectors]))
    assert len(a.spans)==198
    for g,i,j in ((970,0,100),(972,100,198)):
        folder=dest/key/str(g)
        folder.mkdir(parents=True)
        emit(folder,SimpleNamespace(spi=[],writes=a.writes[i:j],acks=a.acks[i:j]))
        (folder/"cycles.json").write_text(json.dumps(a.spans[i:j]))
        for name in ("arrivals.tsv","receipts.bin","expected.txt"):
            assert (folder/name).read_bytes()==(OLD/f"fast/{g}"/name).read_bytes()
        trace=[[g+int(idx>i),op,n,t] for idx,op,n,t in a.inputs if i<=idx<j]
        (folder.parent/f"trace{g}.json").write_text(json.dumps(trace))
    print(key,result,flush=True)
    return result

if __name__=="__main__":
    dest=ROOT/sys.argv[1]
    dest.mkdir()
    results={}
    for tag,elf in [("ref",OLD/"link02/candidate/image.elf"),("fast",ROOT/LINK/"candidate/image.elf")]:
        results[tag]=run(tag,elf,dest)
    assert results["ref"]["reads"][100]["calls"]==777
    assert results["fast"]["reads"][100]["calls"]<777
    results["stop"]=[trial(elf,flag,bad,not bad) for flag,bad in [(16,False),(32,False),(16,True)]]
    (dest/"fat.json").write_text(json.dumps(results,indent=2))
