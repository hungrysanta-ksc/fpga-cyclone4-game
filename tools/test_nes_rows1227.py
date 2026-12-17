# SPDX-License-Identifier: MIT
"""Measure retry paths on linked ARM, then check actual physical bus separately."""
from pathlib import Path
import sys,tempfile
import test_nes_chain1226 as sim
from report_nes_chain1226 import P,pace,split,base,RECEIVER,SPI,REGS
from test_nes_chain1226 import chain,game,patch

ROOT=P/"nes-window1227"
ELF=ROOT/"link02/candidate/image.elf"


def reorder(records):
    old=[x for _,x in records]
    assert old[1][:2]==b"\xe0\x05" and all(x[:2]==b"\xf9\x07" for x in old[2:22])
    return old[:1]+[(0xe108+i*8).to_bytes(2,"big")+x[2:] for i,x in enumerate(old[2:22])]+old[1:2]+old[22:]


def blocks(records):
    out=[]
    buf=b""
    for x in records:
        buf+=x
        if len(buf)>244 or x[:2] in (b"\xe0\x04",b"\xe0\x01",b"\xe0\x03"):
            out.append(buf)
            buf=b""
    assert not buf and len(out)==5
    return out


class Trial(pace.Receiver):
    def transfer(self,uc,addr,size,user):
        self.empty=False
        if uc.mem_read(uc.reg_read(REGS[1]),1)[0]==208 and self.index<len(self.blocks) and (self.prepared or self.index<4):
            self.empty=self.left>0
            if self.empty:self.left-=1
        super().transfer(uc,addr,size,user)
        if self.events[-1]["op"]=="D2":self.left=self.retries

    def status(self):
        if not self.empty:return super().status()
        b=self.blocks
        self.blocks=[]
        r=super().status()
        self.blocks=b
        return r


def measure(words,retries,prefix=True):
    arm=Trial(ELF)
    pace.reset(arm)
    arm.retries=retries
    gap=0
    for g in base.FRAMES:
        arm.gen=g-65
        arm.left=retries
        arm.index=0
        arm.prepared=arm.retired=False
        arm.blocks=blocks(reorder(words[g]) if prefix else [x for _,x in words[g]])
        req=[]
        def call(name='poll'):
            nonlocal gap
            if name=='prepare':
                arm.retired=True
                assert arm.call('nes_native165_prepare',[RECEIVER,1,SPI|1,0])
            elif name=='consume':arm.call('nes_native165_consumed',[RECEIVER])
            else:assert arm.poll(),(g,arm.index,arm.events)
            prev=0
            for event in arm.events:
                req.append((int(event["op"],16),event["n"],gap+event["i"]-prev))
                prev=event["i"]
                gap=0
            gap+=arm.insns-prev
        while arm.index<4:call()
        call('prepare')
        while arm.index<5:call()
        call('consume')
        assert len(req)==18+5*retries
        yield req


def schedule(prefix=True):
    with tempfile.TemporaryDirectory() as td:
        words=split(P/"nes-window1226/chain03",Path(td),6)[1]
    for g,a,b in zip(base.FRAMES,measure(words,0,prefix),measure(words,2,prefix),strict=True):
        j=0
        for i,(op,n,gap) in enumerate(a):
            alt=first=again=0
            if op==208 and i+1<len(a) and a[i+1][0]==209:
                first,again=b[i+2*j+1][2],b[i+2*j+2][2]
                j+=1
            elif op==209:alt=b[i+2*j][2]
            else:assert b[i+2*j]==a[i]
            yield [g,j-int(op!=211 and not (op==208 and not again)),op,n,0,gap,again,first,alt]



def inputs(wd,b):
    sim.inputs(wd,b)
    p=wd/"sram1211_input.svh"
    p.write_text(patch(p.read_text(),
        ("integer retry26;", "integer retry26,first27,alt27;"),
        ('%d %d %d\\n",g14','%d %d %d %d %d\\n",g14'),
        ("argument14,gap14,wait14);","argument14,gap14,wait14,first27,alt27);"),
        ("rc14!=7","rc14!=9"),
        ("gap14-=j14==4 ? 141 : 176;","gap14=alt27;"),
        ("retry26=j14==4 ? 140 : 166;","retry26=first27;")))
    with (wd/"host.txt").open("w") as f:
        for row in schedule(prefix):print(*row,file=f)


def guards(out,questa,board,*,prefix=160):
    from test_nes_refs1219 import guards as previous
    from test_nes_sram1211 import TB,run_process
    previous(out,questa,board)
    with tempfile.TemporaryDirectory() as t:
        wd=Path(t)
        def sim(name,args,label):
            return run_process(questa/(name+".exe"),args,wd,out/(label+".log"),300)
        import shutil
        for path in (board/"nes_native_export203.sv",TB/"rows1227_tb.sv"):
            shutil.copy(path,wd)
        sim("vlib",["work"],"lib27")
        sim("vlog",["-sv","nes_native_export203.sv","rows1227_tb.sv"],"compile27")
        log=sim("vsim",["-c","rows1227_tb",f"-gPREFIX={prefix}","-do","run -all; quit -f"],"aborts")
        assert f"PASS1227 stop={prefix//8+1} direct=1 fallback=1" in log and "** Fatal:" not in log


if __name__=="__main__":
    if "--guards" in sys.argv:
        guards(*map(Path,sys.argv[1:4]))
        sys.exit(0)
    sim.feedback=P/"nes-window1226/check1.json"
    sim.exact=True
    prefix="--pace-only" not in sys.argv
    chain.out_base=P/"nes-window1225"
    chain.split.align=True
    game.bootstrap=chain.split.shifted
    game.SV+=["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
              "nes_sram1211.sv","nes_native_spi165.sv","nes_input_times1035.sv"]
    game.physical=inputs
    game.bench=sim.bench
    game.run(*map(Path,sys.argv[1:5]))
