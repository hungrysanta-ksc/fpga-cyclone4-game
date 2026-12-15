# SPDX-License-Identifier: MIT
"""Feed a common upper envelope over both SysTick offsets to the 69-frame run."""
from warm_nes_card1255 import Retry,ROOT,pressure,HZ,emit,SimpleNamespace
from warm_nes_edge1262 import warm,os,Path,sys,snapshot
from arm_nes_live1264 import Run,lab,REGS
from replay_nes_phase1263 import cart,contents,BASE
from collections import Counter
import math,json

class First(Run):
    next_input=Retry.next_input
    reply=Retry.reply
    def transfer(self,u,pc,size,data):
        ptr=u.reg_read(REGS[1])
        n=u.reg_read(REGS[3])
        self.wire+=n*256
        if u.mem_read(ptr,1)[0]==225:self.spans.append([n,self.insns-self.ends[-1]])
        Retry.transfer(self,u,pc,size,data)

def profile(root,offset,selection=None,*,elf=None):
    lab.STACK=0x2000fd00
    a=First(offset,elf) if elf else First(offset)
    if selection:
        from save_nes_menu1265 import apply
        apply(a,selection)
    a.base_reply=lab.response
    lab.response=a.reply
    feedback=ROOT/"bus01/feedback.txt"
    if elf:
        a.statuses=[0]
        lines=feedback.read_text().splitlines()
        assert [bytes.fromhex(x)[2] for x in lines[:5]]==[16,32,32,48,0]
        feedback=root/f"power-{offset}.txt"
        feedback.write_text("\n".join(lines[4:])+"\n")
    try:a.play_all(feedback)
    finally:lab.response=a.base_reply
    assert a.i==195 and a.stopped and a.acks[:97]==a.acks[97:194] and a.token==34
    assert a.samples==len(a.sectors)*1040 and not a.unread and not a.remaining
    dest=root/str(offset)
    dest.mkdir()
    emit(dest,SimpleNamespace(spi=[],writes=a.writes[97:],acks=a.acks[97:]))
    for f in ("arrivals.tsv","receipts.bin"):
        assert (dest/f).read_bytes()==(ROOT/"final/warm"/f).read_bytes()
    seen=Counter(i for i,_,_ in a.observations)
    lag=[math.ceil(HZ*((n+40+seen[i]*8)*8/2625000+ins*3/84000000)) for i,(n,ins) in enumerate(a.spans[:97])]
    for i in (0,48):lag[i]+=357368+max(pressure(p,ROOT)["input_ticks"] for p in (6,24))+8192
    result=dict(lag=lag,irq=len(a.interrupts),samples=a.samples,service=a.service,offset=offset)
    (dest/"cost.json").write_text(json.dumps(result))
    print(offset,lag[0],lag[48],len(a.interrupts),flush=True)

if __name__=="__main__":
    root=Path(sys.argv[1])
    if sys.argv[2].isdigit():profile(root,int(sys.argv[2]),*sys.argv[3:4],elf=Path(sys.argv[4]) if len(sys.argv)>4 else None)
    else:
        profiles=[json.loads((root/str(n)/"cost.json").read_text())["lag"] for n in (210000,630000)]
        lag=list(map(max,zip(*profiles)))
        assert len(lag)==97
        (root/"first02").mkdir()
        (root/"first02/cost.json").write_text(json.dumps(dict(lag=lag)))
        os.environ.setdefault("NES_RESIDENCY_TIMEOUT","540")
        (root/"final").mkdir()
        clocked=warm.clocked
        warm.clocked=lambda script,**kwargs:snapshot(clocked(script,**kwargs))
        warm.run(root,Path(sys.argv[2]),profile_root=root,transform=lambda b:cart(contents(BASE[1262]/"fit01/inputs")))
