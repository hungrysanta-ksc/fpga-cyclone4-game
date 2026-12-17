# SPDX-License-Identifier: MIT
"""Measure the linked receiver between each D1 CS rise and D2 CS fall."""
from arm_nes_receipt1232 import RECEIVER, Run, cycles
from unicorn.arm_const import UC_ARM_REG_LR


class Blocks(Run):
    def __init__(self,video,timer,tick):
        self.cpu_marks={}
        self.active_block=None
        self.results=[]
        super().__init__(video,timer,tick)
        self.probes={self.sym(k)&~1:k for k in ("logical_record","intern")}
        self.cpu_marks={self.sym(name)&~1:label for name,label in
                        (("crc_xmodem_block","crc"),("nes_native165_packet","packet"))}

    def count(self,uc,addr,size,user):
        # Timestamp before the base instruction counter charges the block.
        if self.active_block is not None and addr in self.cpu_marks:
            self.active_block.setdefault(self.cpu_marks[addr],self.now())
        x=self.active_block
        if x is not None and "packet" in x and "checked" not in x:
            for key,entry in list(x["inside"].items()):
                if addr==entry[0]:
                    x["spent"][key]+=self.now()-entry[1]
                    del x["inside"][key]
            if addr in self.probes:
                k=self.probes[addr]
                assert k not in x["inside"]
                x["calls"][k]+=1
                x["inside"][k]=(uc.reg_read(UC_ARM_REG_LR)&~1,self.now())
        super().count(uc,addr,size,user)

    def dwt(self,uc,kind,addr,size,value,user):
        if self.active_block is not None and "packet" in self.active_block:
            self.active_block.setdefault("checked",self.now())
        super().dwt(uc,kind,addr,size,value,user)

    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40020018 and value==1<<20 and self.bus[0][2][0]==210:
            x=self.active_block
            assert x and x["end"]<x["crc"]<x["packet"]<x["checked"]<self.now()
            assert not x["inside"]
            irq=self.tick if self.point=="cs" else 0
            slack=cycles(self.bus[0][0])-self.now()-irq
            self.results.append(dict(frame=self.g,n=x["n"],gap=self.bus[0][0]-x["edge"],
                return_to_crc=x["crc"]-x["end"],crc_check=x["packet"]-x["crc"],
                restore=x["checked"]-x["packet"],submit=self.now()-x["checked"],
                arm=self.now()-x["end"],irq=irq,slack=slack,calls=x["calls"],inclusive=x["spent"]))
            self.active_block=None
        if addr==0x40020018 and value==16 and self.active and self.bus[0][2][0]==209:
            assert self.active_block is None
            _,u,tx,_=self.bus[0]
            self.active_block=dict(end=self.now(),edge=u,n=len(tx)-3,inside={},
                calls=dict.fromkeys(self.probes.values(),0),spent=dict.fromkeys(self.probes.values(),0))
        super().write(uc,kind,addr,size,value,user)


def profile(video,buses,timer,tick,mode):
    c=Blocks(video,timer,tick)
    for g,bus in buses.items():
        assert c.frame(g,bus,3000 if mode=="retry" else 768,"cs")
        assert c.retry==int(mode=="retry")
    assert [x["slack"] for x in c.results]==c.slack[210]
    assert min(c.slack[210])>0 and len(c.results)==len(buses)*5
    return c.results


def corrupt(video,buses,timer,tick,mode):
    # Inject a failing CRC at each distinct block size. Preserve all
    # previous generations so that tokens and active banks still match.
    checks=[]
    delay=1800 if mode=="retry" else 768
    for g,bus in buses.items():
        for i,(a,u,tx,rx) in enumerate(bus):
            if tx[0]!=209 or len(tx)-3 in checks:continue
            stream=list(bus)
            stream[i]=(a,u,tx,rx[:-1]+bytes([rx[-1]^1]))
            c=Run(video,timer,tick)
            for h,earlier in buses.items():
                if h==g:break
                assert c.frame(h,earlier,delay,"none")
            k=len(c.transactions)
            c.begin(g,stream,0,"none")
            ok=c.step()
            c.time+=delay
            for _ in range(30):
                if not ok or c.uc.mem_read(RECEIVER+8964,1)==b"\2":break
                ok=c.step()
            if ok:
                fn=c.sym("transfer")
                assert c.invoke("nes_native165_prepare",RECEIVER,1,fn,c.ctx)
                while ok and c.bus:
                    ok=c.invoke("nes_native165_poll",RECEIVER,fn,c.ctx)
            assert not ok and len(c.transactions)==k+i+1
            assert c.bus[0][2][0]==210 and c.transactions[-1][0]==209
            checks.append(len(tx)-3)
    assert set(checks)=={252,251,139,161,183,48,60,12}
    return checks
