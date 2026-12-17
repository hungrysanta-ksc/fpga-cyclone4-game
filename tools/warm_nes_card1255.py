# SPDX-License-Identifier: MIT
"""Measure 905/906 in native_frames222, then replay at a whole-field offset."""
from pathlib import Path
import sys,json,math,re
from collections import Counter
from arm_nes_card1255 import Card,REGS,lab,emit,SimpleNamespace
from build_nes_card1255 import protect
from loop_nes_rejoin1249 import Retry
from replay_nes_pace1254 import prev,replay,previous,optimize,ROOT
from schedule_nes_overlap1251 import HZ,pressure,clocked

class First(Card):
    next_input=Retry.next_input
    reply=Retry.reply
    def transfer(self,u,pc,size,data):
        ptr=u.reg_read(REGS[1])
        if u.mem_read(ptr,1)[0]==225:
            self.spans.append([u.reg_read(REGS[3]),self.insns-self.ends[-1]])
        Retry.transfer(self,u,pc,size,data)

def profile(root):
    lab.STACK=0x2000fd00
    a=First(0,root/"link01/candidate/image.elf")
    cost=json.loads((root/"fast/pins.json").read_text())["charge"]
    a.pin_insns=cost
    a.base_reply=lab.response
    lab.response=a.reply
    try:
        a.play_all(ROOT/"bus01/feedback.txt")
        assert a.i==195 and a.stopped and a.acks[:97]==a.acks[97:194]
        a.restore_menu()
        assert a.cart==lab.MENU and a.token==34
    finally:lab.response=a.base_reply
    dest=root/"first02"
    dest.mkdir()
    emit(dest,SimpleNamespace(spi=[],writes=a.writes[97:],acks=a.acks[97:]))
    for f in ("arrivals.tsv","receipts.bin"):
        assert (dest/f).read_bytes()==(ROOT/"final/warm"/f).read_bytes()
    counts=Counter(t[0] for t in a.sectors)
    assert set(counts)=={0,48,97,145,195}
    lag=[math.ceil(HZ*((n+40)*8/2625000+(ins+cost*counts[i])*3/84000000)) for i,(n,ins) in enumerate(a.spans[:97])]
    for i in (0,48):
        lag[i]+=357368+max(pressure(p,ROOT)["input_ticks"] for p in (6,24))+8192
    print(counts,lag[0],lag[48],flush=True)
    (dest/"cost.json").write_text(json.dumps(dict(counts=counts,lag=lag,mail=a.mail,stack=a.low)))

def run(root,mesen,*,profile_root=None,transform=bytes):
    lag=json.loads(((profile_root or root)/"first02/cost.json").read_text())["lag"]
    def timing(script):
        script,n=re.subn(r"local lag=\{[^}]+\}","local lag={"+",".join(map(str,lag))+"}",script)
        assert n==1
        return clocked(script,start="0")
    # Shift the capture start once for the complete 69 frames. Preserve
    # NTSC field parity and keep reset and card time in the switch log.
    prev.ORIGIN=357366*86
    original=prev.migration
    prev.migration=lambda stream:original(stream,timing)
    sys.argv=[sys.argv[0],str(root/"final/keys01"),str(mesen)]
    replay(lambda b:transform(protect(optimize(previous(b)))))

if __name__=="__main__":
    if len(sys.argv)==2:profile(Path(sys.argv[1]))
    else:run(Path(sys.argv[1]),Path(sys.argv[2]))
