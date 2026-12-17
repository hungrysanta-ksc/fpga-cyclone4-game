# SPDX-License-Identifier: MIT
"""Replay linked input, scroll and timer on the shared 1228 wire trace."""
from pathlib import Path
import json, re, struct, sys, tempfile
import report_nes_rows1227 as old
import report_nes_chain1226 as chain
import verify_nes_service1217 as v
from test_nes_gap1228 import ROOT, PRIOR, ELF, base, P
from run_nes_input_arm1192 import RECEIVER, SPI, REGS
from test_nes_service1217 import CTX, DATA


def cycles(t):
    return t*46560//11904


class Service(v.Service):
    call=chain.pace.Receiver.call
    timer_limit=22400
    step=chain.PinReceiver.step

    def transfer(self,uc,addr,size,userdata):
        _,tx,rx,n=(uc.reg_read(reg) for reg in REGS)
        req=bytes(uc.mem_read(tx,n))
        if req[0] in (224,225):
            assert not self.events
            self.events.append((req,self.insns))
            if req[0]==224:
                assert req==b"\xe0"+bytes(19)
                uc.mem_write(rx,self.credit)
        else:
            t,u,request,reply=self.bus.popleft()
            assert req==request and len(reply)==n
            gap=self.pending+self.insns-self.previous
            self.pending=0
            self.previous=self.insns
            if self.borrowed:
                free=cycles(t-self.end)-self.borrowed-gap*3
                assert free>=0,(self.g,free,self.end,t)
                self.free.append(free)
                self.borrowed=0
            else:
                assert abs((t-self.end)*46560-gap*35712)<=46560,(self.g,t,self.end,gap)
            assert abs((u-t)*46560-(2400000+3072000*n))<=46560
            self.end=u
            v.write(self,v.DWT,cycles(u))
            uc.mem_write(rx,reply)
        uc.reg_write(REGS[0],1)

    def send(self,packet):
        self.uc.mem_write(DATA,packet[1:38])
        assert self.call("nes_window184_enqueue",[CTX,DATA,37])
        assert self.events==[(packet[:40],399)] and self.insns==416

    def drain(self,credit):
        self.credit=credit
        assert self.call("nes_window184_drain",[CTX,DATA+128])
        assert self.events[0][1]==98 and self.insns==547
        assert bytes(self.uc.mem_read(DATA+128,12))==credit[7:19]

    def hold(self,side,irq):
        elapsed=3*self.pending
        self.pending=0
        v.write(self,v.DWT,cycles(self.end)+elapsed)
        if side:
            g,t,a,n,p,u=side
            # First falling edge is asynchronous to the D0 CS rise.
            assert g==self.g and t==self.end and a-t in (850,851) and u<self.bus[0][0]
            assert abs((u-a)*46560-(2400000+3072000*n))<=46560
            assert self.call("wait634",[self.ctx,self.guard|1,2,0]) and not self.events
            elapsed+=self.insns*3
            if n==40:
                self.send(p)
            else:
                self.drain(p)
            before=self.events[0][1]
            left=cycles(a-t)-elapsed-3*before
            assert left>0
            self.lead.append(left)
            elapsed=cycles(u-t)+1+3*(self.insns-before)
            v.write(self,v.DWT,cycles(t)+elapsed)
        k=len(self.waits)
        assert self.call("first1217",[RECEIVER,1])
        assert not v.word(self,v.TIM2) and len(self.waits)==k+1
        assert self.waits[k]+elapsed==self.timer_limit
        self.borrowed=elapsed+self.waits[k]+1+3*self.insns+irq
        # The WFI hook models the interrupt latch. Replay both linked
        # bodies separately on this memory image, outside the hook.
        v.write(self,self.symbols["wokefromtimer"],0)
        self.call("TIM2_IRQHandler",[])
        assert self.insns==10 and v.word(self,self.symbols["wokefromtimer"])==1
        self.call("SysTick_Handler",[])
        assert 3*(10+self.insns)+48<=irq and v.word(self,self.symbols["ticks"])==k+1

    def check(self,pins,words,bench,sides,irq,packets):
        self.uc.mem_write(CTX,struct.pack("<IIIII",0,SPI|1,self.guard|1,CTX,4))
        self.uc.mem_write(CTX+35,b"\1")
        for packet in packets[:-6]:
            self.send(packet)
            self.drain(packet[40:])
        self.uc.mem_map(v.TIM2+4096,0x2f000)
        self.uc.mem_map(0x42001000,0xfff000)
        self.end=bench[970][1]
        self.free=[]
        self.lead=[]
        self.pending=self.borrowed=0
        _,fields=chain.layout(ELF)
        counts={}
        chain.pace.reset(self)
        for g in base.FRAMES:
            self.g=g
            self.idle=0
            self.bus=chain.deque(pins[g])
            start=len(self.waits)
            prefix=0
            while self.bus:
                t,_,q,_=self.bus[0]
                if q[0]==208 and t-self.end>6000:
                    self.hold(sides.pop(self.end,None),irq)
                    prefix+=int(self.end>pins[g][prefix_end(pins[g])][1])
                if q[0]==211:
                    self.step("prepare",1,SPI|1,0)
                else:
                    self.step("poll",SPI|1,0)
                assert not self.idle and not self.borrowed
            assert bytes(self.uc.mem_read(RECEIVER+fields["generation"],2))==(g-969).to_bytes(2,"little")
            assert bytes(self.uc.mem_read(RECEIVER+fields["usage"]+128,512))==chain.raw_rows(words[g])
            self.step("consumed")
            counts[g]=[len(self.waits)-start,prefix]
        assert not sides and len(self.lead)==12 and len(self.free)==len(self.waits)
        return dict(wakes=len(self.waits),wake_by_frame=counts,prefix=sum(x[1] for x in counts.values()),
                    irq_cycles=irq,min_retry_cycles=min(self.free),min_output_cycles=min(self.lead),
                    timer_range=[min(self.waits),max(self.waits)])


def prefix_end(bus):
    return next(i for i,x in enumerate(bus) if x[2][0]==210)


def prefix_runtime(pins,bench):
    c=Service(ELF)
    c.uc.mem_map(v.TIM2+4096,0x2f000)
    c.uc.mem_map(0x42001000,0xfff000)
    c.g=970
    c.pending=c.previous=c.borrowed=c.idle=0
    c.end=bench[970][1]
    c.bus=chain.deque(pins[970])
    c.free=[]
    c.lead=[]
    chain.pace.reset(c)
    # Set up the real runtime with the RUN and tick guards held valid.
    for off,value in [(12,SPI|1),(16,c.guard|1),(20,c.guard|1),(24,0),(1384,6000)]:
        v.write(c,c.ctx+off,value)
    stop=pins[970][prefix_end(pins[970])+2][1]
    while c.end<stop:
        if c.bus[0][0]-c.end>6000:
            c.hold(None,381)
        c.step("poll",SPI|1,0)
    assert c.end==stop
    n=len(c.waits)
    c.previous=0
    c.borrowed=22400
    assert c.call("nes_runtime165_step",[c.ctx]) and len(c.waits)==n+1
    assert c.end==pins[970][prefix_end(pins[970])+3][1]
    cost=c.insns
    # An unrelated wake returns to the caller. A subsequent STOP must
    # reject the next step, even when a row prefix is still outstanding.
    c.timer=False
    left=len(c.bus)
    assert c.call("nes_runtime165_step",[c.ctx]) and len(c.waits)==n+2
    c.uc.mem_write(c.guard-8,b"\0\x20\x70\x47")
    v.write(c,c.ctx+20,(c.guard-8)|1)
    assert not c.call("nes_runtime165_step",[c.ctx])
    assert c.uc.mem_read(c.ctx+1406,1)==b"\2" and len(c.bus)==left and len(c.waits)==n+2
    return cost


def sideband(folder,p,pins,packets):
    log=(folder/f"game-{p}.log").read_text()
    stamps=re.findall(r"^# RETIRE1218 (\d+) (\d+) (\d+)",log,re.M)
    assert [(int(phase),int(g)) for phase,g,_ in stamps]==[(p,g) for g in base.FRAMES]
    retire={int(g):int(t) for _,g,t in stamps}
    sides=[]
    with (folder/f"game-{p}.txt").open() as f:
        for line in f:
            if line.startswith("SIDE28 "):
                _,g,t,a,n,payload,u=line.split()
                sides.append((int(g),int(t),int(a),int(n),bytes.fromhex(payload),int(u)))
    assert len(sides)==12
    delays={}
    for i,g in enumerate(base.FRAMES):
        bus=pins[g]
        k=prefix_end(bus)
        a,b=sides[i*2:i*2+2]
        assert a[0]==b[0]==g and a[3]==40 and b[3]==20
        assert a[4]+b[4]==packets[g-907]
        assert a[1]==bus[k+2][1] and b[1]==bus[k+4][1]
        assert a[-1]<retire[g]<b[2]
        delays[g]=dict(d2=bus[k][1],enqueue=a[2],enqueued=a[-1],retired=retire[g],credit=b[2],drained=b[-1])
    return {x[1]:x for x in sides},delays


def phase(folder,dest,p,irq,overhead):
    old.ELF=chain.ELF=ELF
    z=old.phase(folder,dest,p)
    _,words,_,_,_,pins=chain.split(folder,dest,p)
    with tempfile.TemporaryDirectory() as t:
        assert pins==chain.split(PRIOR/"chain01",Path(t),p)[-1]
    bench=base.measurements(folder,p)
    packets=list(map(bytes.fromhex,(P/"nes-window1218/output.txt").read_text().splitlines()))
    sides,delays=sideband(folder,p,pins,packets)
    step=prefix_runtime(pins,bench)
    stats=Service(ELF).check(pins,words,bench,sides,irq,packets)
    # Charge a complete runtime step again, including its poll and timer
    # calls. This double counts work and is deliberate extra headroom.
    stats["extra_step_margin"]=stats["min_retry_cycles"]-3*max(step,overhead)
    assert stats["extra_step_margin"]>0 and stats["wakes"]*255==z["idle_polls"]
    z["control_idle_polls"]=z.pop("idle_polls")
    z.update(service=stats,step=step,traffic_with_output=z["traffic"]+360)
    for g,x in z["frames"].items():
        x["control_idle_polls"]=x.pop("idle_polls")
        x["output"]={k:t-bench[g][1] for k,t in delays[g].items()}
        assert x["first_d2"]==x["output"]["d2"]<x["output"]["drained"]<x["counts"]
    return z


def queue(cpu,p):
    path=cpu/f"s1-p{p}-c1"
    q=base.old.rows(path/"queue.log")
    acks=[(g,t) for g,t,o,x,y in q if o==2 and x==0x601c and y==165]
    assert [g for g,t in acks]==list(range(907,976))
    dma={}
    for line in (path/"dma-events").read_text().splitlines():
        g,op,t,*_=line.split()
        if op=="begin":dma.setdefault(int(g),int(t))
    margin=min(dma[g]-t for g,t in acks)
    assert margin>0
    events=base.old.rows(path/"events")
    return dict(empty=sum(x==24576 and not y for g,t,o,x,y in q),
                to_dma=margin,last_ack=events[-1][7],packets=len(acks))


def safeguards(guards,*,root=ROOT,link="link01",fault="fault03",board_stage=old.stage,cpu="cpu03",prefix=160,check_prefix=old.negatives):
    checks=base.old.result(1227)["guards"]
    checks["aborts"]=[f"PASS1227 stop={prefix//8+1} direct=1 fallback=1"]
    for name,markers in checks.items():
        log=(guards/(name+".log")).read_text()
        assert "Errors: 0," in log and all(s in log for s in markers)
    area=base.old.area(root/"fit01",board_stage,1223)
    area["changed_inputs"]={k:x for k,x in area["changed_inputs"].items()
        if base.old.digest(P/"nes-window1223/fit02/inputs"/k)!=x}
    linked=json.loads((root/link/"link.json").read_text())["candidate"]
    assert linked["free"]>=0 and linked["bytes"]+linked["free"]==212992
    v.ELF=ELF
    packet=bytes.fromhex((P/"nes-window1218/output.txt").read_text().splitlines()[0])
    with tempfile.TemporaryDirectory() as t:
        bad=check_prefix(chain.split(old.PRIOR,Path(t),6)[1][970])
    faults=[]
    for mode in ("stop","copy","identity"):
        path=root/fault/mode/"s1-p6-c1"
        assert (path/"error").read_text().endswith("CPU rejected 970")
        assert base.old.rows(path/"events")==base.old.rows(root/cpu/"s1-p6-c1/events")[:63]
        assert not any(x.startswith("970 ") for x in (path/"dma-events").read_text().splitlines())
        faults.append(mode)
    return dict(cpu_rejected=faults,arm=base.old.digest(ELF),linked=linked,area=area,guards=checks,negative=bad,
                timer_cases=v.guard_cases(ELF,22400),runtime=v.runtime_probe(ELF,22400),
                corrupt_credit=v.reject_e0(packet))


def report(folder,cpu,guards):
    v.ELF=old.ELF=ELF
    timer,ticks=v.irq_profile()
    irq=3*(timer+max(ticks))+48
    out=safeguards(guards)
    prior=base.old.result(1227)
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        inputs={p:phase(folder,dest,p,irq,out["runtime"]["wake"]) for p in (6,24)}
        prev=prior["phases"]["6"]["frames"]["973"]["commit_delay"]
        assert prev>5
        edge=base.measurements(PRIOR/"chain01",6)[973][6]+prev
        output=base.report(dest,cpu,retire973=edge)
        out["retire973"]=edge
    for p,z in inputs.items():
        ref=prior["phases"][str(p)]
        native=output["phases"][p]
        z.update({k:native[k] for k in ("trace","intervals","latest","ack")})
        z["ack_delta"]=z["ack"]-ref["ack"]
        z["queue"]={name:queue(path,p) for name,path in (
            ("1227",PRIOR/"cpu01"),("blocking",ROOT/"cpu01"),
            ("interleave",ROOT/"cpu02"),("paired",cpu))}
        assert z["ack_delta"]<=0 and z["queue"]["paired"]["last_ack"]==z["ack"]
        assert z["queue"]["paired"]["empty"]<z["queue"]["1227"]["empty"]
        for g,x in z["frames"].items():
            check=native["frames"][g]
            x.update({k:check[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                  "mask_on","write_offset","commit_delay","conflicts","hits","misses","display_line","bg_mismatch","obj_mismatch")})
            assert not x["ack_shift"] and x["after_ack"]>0
            for k in ("first_d1","first_d2","end_d2","commit_d2","release"):
                assert x[k]==ref["frames"][str(g)][k]
    return dict(**out,phases=inputs,irq=dict(timer=timer,systick=[min(ticks),max(ticks)]),
        scope="Live NES core 970..975, output scroll 907..975 in continuous 65816 replay. "
              "Linked ARM poll, yield, timer, IRQ and enqueue/drain functions replayed against pins. "
              "CPI3 with modeled interrupt entry/exit, WFI and bus callbacks. External scheduler, "
              "prebuilt scroll, ready RUN guard, warm queue checkpoint. Not a physical FPS test.")


if __name__=="__main__":
    result=report(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
