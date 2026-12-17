# SPDX-License-Identifier: MIT
"""Clock the existing receiver against the exact four cold pages from 1250."""
import sys,json
import arm_nes_epoch1250 as epoch
from arm_nes_epoch1250 import W,Live,run
from test_nes_runtime1246 import REGS
ROOT=W.parent/"nes-window1251"

class Profile(Live):
    def __init__(self,elf):
        super().__init__(elf)
        self.marks=[]
        Profile.instance=self

    def device(self,u,pc,size,name):
        if name in ("f_open","f_close"):
            self.marks.append([name,self.i,self.cost+self.insns])
        super().device(u,pc,size,name)

    def transfer(self,u,pc,size,data):
        _,ptr,dst,n=(u.reg_read(r) for r in REGS)
        op=u.mem_read(ptr,1)[0]
        now=self.cost+self.insns
        before=self.i
        super().transfer(u,pc,size,data)
        if op in (208,209,210,211):
            self.trace.append([self.first+self.gen-905,op,n,now])
        if op==225 and not before:self.marks.append(["first",self.i,now])

def profile(out):
    epoch.Live=Profile
    sizes=json.loads((W/"spi01/blocks.json").read_text())
    chunks=iter(bytes.fromhex(row[3:])[:-2] for row in (W/"spi01/rx.txt").read_text().splitlines() if row.startswith("d1 "))
    groups=[[next(chunks) for _ in page] for page in sizes]
    with (out/"host.txt").open("w") as f:
        for first in (970,972):
            Profile.trace=[];Profile.first=first
            run(out/str(first),first,lambda g,_:groups[g-970])
            (out/str(first)/"marks.json").write_text(json.dumps(Profile.instance.marks))
            for name in ("arrivals.tsv","receipts.bin","wire.txt"):
                assert (out/str(first)/name).read_bytes()==(W/f"cpu07/{first}"/name).read_bytes()
            (out/f"trace{first}.json").write_text(json.dumps(Profile.trace))
            for g in (first,first+1):
                last=0
                for frame,op,n,t in Profile.trace:
                    if frame!=g:continue
                    print(g,op,n,t-last if last else 0,file=f)
                    last=t
if __name__=="__main__":
    folder=ROOT/sys.argv[1]
    folder.mkdir(parents=True)
    if len(sys.argv)>2:epoch.ELF=ROOT/sys.argv[2]/"candidate/image.elf"
    profile(folder)
