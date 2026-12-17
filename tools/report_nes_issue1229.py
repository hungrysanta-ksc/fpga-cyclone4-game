# SPDX-License-Identifier: MIT
"""Bound the foreground retry path by replaying the linked runtime on pin slots."""
from pathlib import Path
import json, struct, sys, tempfile
import report_nes_gap1228 as prev
from report_nes_gap1228 import v, chain, base, PRIOR, RECEIVER, SPI, REGS, DATA, cycles, Service
from test_nes_issue1229 import ROOT, ELF, prior
from build_nes_issue1229 import stage
from unicorn import UC_HOOK_MEM_READ


class Loop(Service):
    running=False

    def hold(self,side,irq):
        if side and side[3]==40:
            self.snap[self.g]=(bytes(self.uc.mem_read(RECEIVER,self.size)),self.pending)
        super().hold(side,irq)

    def clock_at_hook(self):
        return self.elapsed+3*(self.insns-self.last)

    def dwt(self,uc,kind,addr,size,value,user):
        if self.running:
            v.write(self,v.DWT,cycles(self.origin)+self.clock_at_hook())

    def wake(self,uc,addr,size,user):
        super().wake(uc,addr,size,user)
        if not self.running:return
        if self.timer:
            self.elapsed+=self.waits[-1]+1+self.timer_cost
            if self.point=="wake":self.elapsed+=self.tick
        else:
            self.elapsed+=self.waits[-1]//2+self.tick

    def transfer(self,uc,addr,size,user):
        if not self.running:return super().transfer(uc,addr,size,user)
        _,tx,rx,n=(uc.reg_read(reg) for reg in REGS)
        req=bytes(uc.mem_read(tx,n))
        if req[0]==208:
            a,u,expected,reply=self.bus.popleft()
            assert self.slot is None and req==expected
            self.end=u
        else:
            g,t,a,count,raw,u=self.slot
            assert self.origin==t and n==count
            self.slot=None
            if n==40:
                assert req==raw,(req.hex(),raw.hex())
                reply=bytes(n)
                if self.point=="stop":
                    v.write(self,self.ctx+20,(self.guard-8)|1)
            else:
                assert req==b"\xe0"+bytes(19)
                reply=bytearray(raw)
                if self.point=="crc":reply[19]^=1
                if self.point=="stale":
                    reply[15]^=1
                    reply[19]=v.crc(reply[1:19],8)
                reply=bytes(reply)
        # The SPI driver may wait for its assigned CS edge. It cannot
        # issue before the linked caller has actually produced the bytes.
        free=cycles(a-self.origin)-self.clock_at_hook()
        assert free>=0,(self.g,self.point,req[0],free)
        self.margin[req[0]].append(free)
        self.last=self.insns
        self.elapsed=cycles(u-self.origin)+1
        if req[0]!=208 and self.point=="cs":self.elapsed+=self.tick
        uc.mem_write(rx,reply)
        uc.reg_write(REGS[0],1)

    def prepare(self,job,w,g,point):
        self.uc.mem_write(DATA,self.scroll[g])
        self.uc.mem_write(job,struct.pack("<IIHHB",DATA,g-905,g-905,g-969,0))

    def retained(self,job):
        return v.word(self,job)==DATA

    def expected_count(self,g):
        return g-906

    def expected_failure(self,point):
        return {"stop":0,"crc":2,"stale":2}.get(point)

    def attempt(self,g,bus,sides,delay,point):
        self.g=g
        ctx=self.ctx
        w=ctx+28
        job=self.symbols["issue1229"]
        src,pending=self.snap[g]
        self.uc.mem_write(RECEIVER,src)
        self.uc.mem_write(ctx,bytes(1416))
        for off,value in [(0,RECEIVER),(12,SPI|1),(16,self.guard|1),(20,self.guard|1),
                          (1384,6000),(1410,7)]:
            v.write(self,ctx+off,value)
        self.uc.mem_write(w,struct.pack("<IIIIIHH",self.symbols["wait634"]|1,
                    self.symbols["transfer"]|1,self.symbols["guard"]|1,ctx,4,g-907,g-907))
        self.uc.mem_write(w+35,b"\1")
        k=prev.prefix_end(bus)+2
        self.end=bus[k][1]
        stop=next(j for j in range(k+1,len(bus)) if bus[j][3][2]&1)
        assert all(x[2][0]==208 for x in bus[k+1:stop+1])
        self.bus=chain.deque(bus[k+1:stop])
        polls=len(self.bus)
        assert polls>=3
        self.point=point
        self.margin=chain.defaultdict(list)
        steps=0
        for i in range(polls):
            self.origin=self.end
            self.slot=sides.get(self.origin)
            self.elapsed=3*pending
            if not i:
                self.elapsed+=delay
                # Independent immutable copy from previous generation,
                # not the expected E1 wire bytes.
                self.prepare(job,w,g,point)
            if point=="entry":self.elapsed+=self.tick
            for retry in range(2):
                self.last=0
                self.timer=point!="early" or retry==1
                steps+=1
                ok=self.call("nes_runtime165_step",[ctx])
                if not ok:
                    code=self.uc.mem_read(ctx+1406,1)[0]
                    assert self.expected_failure(point)==i,(g,i,code,point,dict(self.margin))
                    # E0 can convey a valid credit count but a stale identity.
                    # Neither grants publication. Check sticky failure on reentry.
                    assert code and len(self.bus)==polls-i and self.retained(job)
                    assert not self.call("nes_runtime165_step",[ctx]) and len(self.bus)==polls-i
                    return code
                assert not v.word(self,v.TIM2)
                if self.timer:break
                assert len(self.bus)==polls-i and self.slot is None
                self.elapsed=self.clock_at_hook()
            pending=self.insns-self.last
            assert len(self.bus)==polls-1-i and self.end==bus[k+1+i][1]
        assert not v.word(self,job) and not self.bus
        assert struct.unpack("<HH",self.uc.mem_read(w+20,4))==(self.expected_count(g),)*2
        assert [len(self.margin[x]) for x in (225,224,208)]==[1,1,polls]
        assert self.expected_failure(point) is None
        return [steps,polls]+[min(self.margin[x]) for x in (225,224,208)]


def runtime(folder,p,timer,tick,loop=Loop):
    prev.ELF=chain.ELF=v.ELF=ELF
    with tempfile.TemporaryDirectory() as t:
        _,words,_,_,_,pins=chain.split(folder,Path(t),p)
    bench=base.measurements(folder,p)
    packets=list(map(bytes.fromhex,(prev.P/"nes-window1218/output.txt").read_text().splitlines()))
    sides,_=prev.sideband(folder,p,pins,packets)
    c=loop(ELF)
    c.snap={}
    c.scroll={g:(prev.P/f"nes-delta231/test07/frame{g-1}.metadata").read_bytes()[5152:5173]
              for g in base.FRAMES}
    c.size=chain.layout(ELF)[0]
    c.check(pins,words,bench,sides.copy(),timer+tick,packets)
    c.uc.mem_write(c.guard-8,b"\0\x20\x70\x47")
    c.uc.hook_add(UC_HOOK_MEM_READ,c.dwt,begin=v.DWT,end=v.DWT+3)
    c.timer_cost=timer
    c.tick=tick
    c.running=True
    return c,pins,sides


def stress(folder,p,timer,tick):
    c,pins,sides=runtime(folder,p,timer,tick)
    tests={}
    for delay in (0,256,512,768):
        for point in ("none","entry","cs","wake","early"):
            items=[c.attempt(g,pins[g],sides,delay,point) for g in base.FRAMES]
            steps,polls,e1,e0,d0=zip(*items)
            assert sum(steps)==sum(polls)*(2 if point=="early" else 1)
            tests[f"{delay}_{point}"]=dict(steps=sum(steps),negative=sum(polls),
                                          E1=min(e1),E0=min(e0),D0=min(d0))
    bad={}
    for mode,code in (("stop",2),("crc",5),("stale",5)):
        cases=[c.attempt(g,pins[g],sides,512,mode) for g in base.FRAMES]
        assert cases==[code]*len(cases)
        bad[mode]=len(cases)
    # Extrapolate no further than the measured worst entry. Above this
    # point the same CS slot can no longer be assumed.
    assert tests["0_entry"]["E1"]-768==tests["768_entry"]["E1"]
    return dict(conditions=tests,runs=len(tests)*len(base.FRAMES),rejected=bad,
                max_entry_delay=tests["0_entry"]["E1"],
                slack={k:min(z[k] for z in tests.values()) for k in ("E1","E0","D0")})


def report(folder,cpu,guards,*,root=ROOT,link="link04",receiver="cpu03",exercise=stress):
    prev.ELF=prev.old.ELF=chain.ELF=v.ELF=ELF
    assert cpu.resolve()==(root/receiver).resolve()
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    out=prev.safeguards(guards,root=root,link=link,fault="fault01",board_stage=stage,cpu=receiver)
    a,b=base.old.result(1227),base.old.result(1228)
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        # Re-linking the runtime must not change any of the simulator's
        # receiver transaction gaps, scroll bytes or enqueue/drain costs.
        prior.rows.ELF=prev.ROOT/"link01/candidate/image.elf"
        before=list(prior.rows.schedule())
        prior.rows.ELF=prior.sender.ELF=ELF
        assert before==list(prior.rows.schedule())
        assert set(prior.sender.packets(dest/"out"))=={(399,17,98,449)}
        assert (dest/"out").read_bytes()==(prev.P/"nes-window1218/output.txt").read_bytes()
        inputs={p:prev.phase(folder,dest,p,timer+tick,out["runtime"]["wake"]) for p in (6,24)}
        # As in 1228, require retirement at the exact first legal edge
        # or later if SRAM remains occupied. This trace has no such stall.
        edge=base.measurements(folder,6)[973][6]+5
        assert edge<=b["retire973"]
        output=base.report(dest,cpu,retire973=edge)
    for p,z in inputs.items():
        native=output["phases"][p]
        z.update({k:native[k] for k in ("trace","intervals","latest","ack")})
        z["queue"]=prev.queue(cpu,p)
        z["ack_delta"]={k:z["ack"]-ref["phases"][str(p)]["ack"]
                        for k,ref in (("1227",a),("1228",b))}
        assert z["ack_delta"]["1227"]<0 and z["queue"]["last_ack"]==z["ack"]
        z["loop"]=exercise(folder,p,timer,tick)
        ref=b["phases"][str(p)]
        for g,x in z["frames"].items():
            check=native["frames"][g]
            x.update({k:check[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                "mask_on","write_offset","commit_delay","conflicts","hits","misses","display_line",
                "bg_mismatch","obj_mismatch","prg","apu")})
            assert not x["ack_shift"] and x["after_ack"]>0 and x["release"]<=35102
            before=ref["frames"][str(g)]
            for k in ("first_d1","first_d2","end_d2","commit_d2","release"):
                assert x[k]==before[k]
            x["ready_shift"]=x["ready"]-before["ready"]
            x["poll_shift"]=x["ready_shift"]+x["new_poll_margin"]-before["new_poll_margin"]
            if g in (970,971):
                # Directory savings need not add linearly across a ROM
                # arbitration boundary. Check the actual arrival improvement.
                assert x["hits"]==before["hits"]==96 and x["misses"]==before["misses"]==8
                assert x["ready_shift"]<=-96
    f=inputs[6]["frames"][970]
    assert f["new_poll_margin"]>8 and f["dma_margin"]>676
    return dict(**out,phases=inputs,retire973=edge,timer_cost=timer,tick_cost=tick,
        scope="Live game, contended SRAM and shared ROM 970..975. Continuous 65816 replay 907..975. "
              "Linked ARM runtime step from first service slot after prefix D2 through last empty D0, "
              "warm receiver checkpoints, immutable previous scroll and ready RUN callbacks. "
              "IRQ costs include linked bodies and modeled entry/exit. CPI3, gated CS deadlines, "
              "timer and bus hooks. Positive D0 and remaining input verified by linked receiver replay. "
              "Not full firmware boot, pixel equality or physical FPS.")


if __name__=="__main__":
    result=report(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
