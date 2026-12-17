# SPDX-License-Identifier: MIT
"""Charge the video handoff, CS launch, turnaround and one pre-CS retry."""
import struct,sys,tempfile,json
from pathlib import Path
from driver_nes_handoff1231 import profile
import report_nes_issue1229 as linked
from report_nes_issue1229 import base,chain,prev,v,REGS,RECEIVER,SPI,cycles
from test_nes_handoff1231 import CONTROL,ROOT
from report_nes_lead1230 import view,pairs
from run_nes_input_arm1192 import Receiver,D1

VIDEO=0x20028000
RESIDENT=0x20030000
ELF=ROOT/"link03/candidate/image.elf"


class Producer(Receiver):
    """Build previous video from the committed legacy blocks for the same capture."""
    def call(self,name,args):
        if name=="nes_native165_consumed" and self.save:
            # Cold allocation exercises the planner, without pricing the
            # full fallback planner as part of the short direct handoff.
            self.uc.mem_write(SPI-16,b"\x01\x20\x70\x47")
            self.uc.mem_write(0x2003f000,struct.pack("<II",(SPI-16)|1,0))
            super().call("nes_resident211_reset",[RESIDENT])
            assert super().call("nes_resident211_begin",[RESIDENT,1,1,self.gen-904])
            assert super().call("nes_native_video211_plan",
                                [RECEIVER,self.symbols["native_palette165"],VIDEO,RESIDENT])
            self.planner=self.insns
            self.video=bytes(self.uc.mem_read(VIDEO,15912))
            assert struct.unpack_from("<HH",self.video,15896)==(21,self.gen-904)
            assert self.video[15903] and not self.video[15905]
        if name=="nes_native165_consumed":
            self.raster=tuple(bytes(self.uc.mem_read(RECEIVER+i,n)) for i,n in ((2112,224),(3424,1792)))
        return super().call(name,args)


def produce(words):
    src=chain.defaultdict(list)
    for row in D1.read_text().splitlines():
        g,i,b=row.split()
        assert len(src[int(g)])==int(i)
        src[int(g)].append(bytes.fromhex(b))
    full,direct=Producer(ELF),Producer(ELF)
    direct.save=False
    for c in (full,direct):chain.pace.reset(c)
    frames={}
    stats={}
    for g in range(905,max(base.FRAMES)):
        full.save=g+1 in base.FRAMES
        full.measure(g,src[g])
        if not full.save:continue
        frames[g+1]=full.video
        expected=(prev.P/f"nes-delta231/test07/frame{g}.metadata").read_bytes()[5152:5173]
        assert full.video[13856:13877]==expected
        if g in words:
            direct.measure(g-65,prev.old.blocks([x for _,x in words[g]]))
            assert direct.raster==full.raster
        stats[g]=dict(planner_reference_instructions=full.planner,live_rows_checked=g in words)
    return frames,stats


class Owner(linked.Loop):
    # Use the loaded video's HDMA array, not an injected job pointer. The
    # previous sink generation is independent of the current input ordinal.
    def check(self,pins,*args):
        self.videos,self.produced=produce(args[0])
        self.pre={}
        self.anchor={row[1]:row for bus in pins.values() for row in [bus[prev.prefix_end(bus)+2]]}
        return super().check(pins,*args)

    def prepare(self,job,w,g,point):
        ctx=self.ctx
        v.write(self,ctx+1372,RESIDENT)
        self.uc.mem_write(RESIDENT,bytes(6032))
        self.uc.mem_write(RESIDENT+2560,b"\xff"*288)
        self.uc.mem_write(RESIDENT+3201,b"\1\1")
        self.uc.mem_write(job,bytes(16))
        v.write(self,ctx+4,VIDEO)
        self.uc.mem_write(VIDEO,self.videos[g])
        self.uc.mem_write(ctx+84,struct.pack("<IH",g-905,g-905))
        self.uc.mem_write(ctx+98,b"\1")
        if point=="elapsed":self.elapsed+=self.tick
        if point=="busy":self.uc.mem_write(w+22,struct.pack("<H",g-908))
        if point=="wrong":self.uc.mem_write(ctx+88,b"\0\0")
        if point=="short":self.uc.mem_write(VIDEO+15896,b"\x14\0")
        if point=="bad_end":self.uc.mem_write(VIDEO+13876,b"\1")
        if point=="invalid":self.uc.mem_write(VIDEO+15903,b"\0")
        if point=="spi_failed":v.write(self,w+4,(self.guard-8)|1)
        self.retries=0
        self.sent=0
        self.next_cost=0
        # Replay the receiver step which read the empty D0. Its own
        # CRC-checked timestamp anchors admission, including driver return.
        self.tracking=False
        self.primer=True
        delay=self.elapsed-3*self.snap[g][1]
        self.uc.mem_write(RECEIVER,self.pre[g])
        self.last=self.elapsed=0
        assert super().call("nes_runtime165_step",[ctx])
        assert not self.primer and not v.word(self,job)
        self.prior_tail=self.clock_at_hook()
        self.elapsed=self.prior_tail+delay
        stamp=v.word(self,RECEIVER+8978)
        self.stamp=stamp-cycles(self.origin)
        self.admission=[]
        self.tracking=True
        assert 0<self.stamp<=self.prior_tail
        got=bytearray(self.uc.mem_read(RECEIVER,self.size))
        got[8978:8982]=self.snap[g][0][8978:8982]
        assert got==self.snap[g][0]

    def dwt(self,uc,*args):
        super().dwt(uc,*args)
        if self.running and not self.primer and not self.sent and getattr(self,"tracking",False):
            self.admission.append(self.clock_at_hook()-self.stamp)

    def transfer(self,uc,addr,size,user):
        if not self.running:
            if getattr(self,"bus",None) and self.bus[0][1] in self.anchor:
                self.pre[self.g]=bytes(uc.mem_read(RECEIVER,self.size))
            return super().transfer(uc,addr,size,user)
        tx=uc.reg_read(REGS[1])
        if getattr(self,"resetting",False):
            assert bytes(uc.mem_read(tx,20))==b"\xe0"+bytes(19)
            ack=b"\xf7"+bytes(17)
            uc.mem_write(uc.reg_read(REGS[2]),b"\0"+ack+bytes([v.crc(ack,8)]))
            uc.reg_write(REGS[0],1)
            self.resetting=False
            return
        if self.primer:
            self.primer=False
            t,u,req,reply=self.anchor[self.origin]
            assert bytes(uc.mem_read(tx,8))==req and not (reply[2]&1)
            uc.mem_write(uc.reg_read(REGS[2]),reply)
            uc.reg_write(REGS[0],1)
            self.elapsed=self.costs[208][-1]
            self.last=self.insns
            return
        op=uc.mem_read(tx,1)[0]
        if op==225:
            self.sent+=1
            assert self.sent==1
            if self.retries:self.slot=self.late[self.origin]
            assert self.slot[3]==40
        head,_,_,tail=self.costs[op]
        self.elapsed+=head
        super().transfer(uc,addr,size,user)
        if op==225 and self.point=="ambiguous":
            # CS has already risen. The transfer could have reached the FPGA.
            uc.reg_write(REGS[0],0)
        if op==208:
            # The next iteration uses the last D0 end as its origin.
            self.next_cost=tail
        else:
            self.elapsed+=tail

    def call(self,name,args):
        if not self.running:return super().call(name,args)
        job=self.symbols["issue1229"]
        if self.next_cost:
            self.elapsed+=self.next_cost
            self.next_cost=0
        polled=len(self.bus)
        ok=super().call(name,args)
        if ok and self.uc.mem_read(job+12,1)==b"\4":
            assert not self.sent and not self.retries and not self.margin and polled==len(self.bus)
            assert v.word(self,job)==self.symbols["scroll1231"]
            assert bytes(self.uc.mem_read(v.word(self,job),21))==self.scroll[self.g]
            self.retries=1
            self.elapsed=self.clock_at_hook()
            self.last=0
            # Producer may reuse scratch now. An early wake or STOP must
            # not issue a second copy or consume a receiver status.
            self.uc.mem_write(VIDEO+13856,bytes([0xcc])*21)
            if self.point=="cancel":v.write(self,self.ctx+20,(self.guard-8)|1)
            if self.point=="moved_source":self.uc.mem_write(RECEIVER+8930,b"\xff\xff")
            if self.point=="changed":v.write(self,self.ctx+84,123456)
            if self.point=="expire":self.elapsed+=7200
            ok=super().call(name,args)
        if ok and not self.timer and len(self.bus)<polled:
            # Long transfers may consume the timer interval entirely.
            self.timer=True
        return ok

    def retained(self,job):
        ptr=0 if self.point in ("wrong","invalid","bad_end","short") else self.symbols["scroll1231"]
        return v.word(self,job)==ptr

    def expected_failure(self,point):
        if point in ("busy","wrong","invalid","bad_end","short","spi_failed","cancel","expire","changed","elapsed","ambiguous","moved_source"):
            return 0
        return super().expected_failure(point)

    def cold(self):
        # Before COMMON: no stale map, resident hit or prepared write may
        # authorize reuse. The runtime's sticky error has already been retried.
        r=RESIDENT
        read=self.uc.mem_read
        assert read(r+3201,3)==bytes([0,0,1])
        assert read(r+2560,288)==bytes(288) and read(r+3152,16)==b"\xff"*16
        assert not super().call("nes_resident211_prepare",[r,0,0,0])
        # Model COMMON reset of the sink with an empty, CRC-checked E0.
        self.resetting=True
        self.uc.mem_write(0x2003f000,struct.pack("<8I",SPI|1,self.guard|1,self.guard|1,0,6000,r,1,1))
        assert super().call("nes_runtime165_begin",[self.ctx,RECEIVER,VIDEO,VIDEO+9248])
        assert not self.resetting and read(r+3201,3)==bytes(3)
        job=self.symbols["issue1229"]
        assert not v.word(self,job) and not v.word(self,job+4) and not read(job+12,1)[0]
        assert v.word(self,self.ctx+48)==0
        self.uc.mem_write(0x2003f000,struct.pack("<II",self.guard|1,self.ctx))
        assert super().call("nes_resident211_begin",[r,1,1,1])
        assert super().call("nes_resident211_prepare",[r,0,0,0])
        assert read(r+3168,8)==b"\xff"*8


def bind():
    prev.ELF=prev.old.ELF=chain.ELF=v.ELF=linked.ELF=ELF


def observed(folder,pins,p,retry):
    packets=list(map(bytes.fromhex,(prev.P/"nes-window1218/output.txt").read_text().splitlines()))
    sides,delays=prev.sideband(folder,p,pins,packets)
    for g,t,a,n,raw,u in sides.values():
        offset=2998 if retry and n==40 else 1698
        assert a-t in (offset-1,offset)
        assert abs((u-a)*46560-(11214286+24178572+3072000*n))<=46560
    return sides,delays


def run_path(folder,cpu,retry):
    bind()
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        inputs={}
        for p in (6,24):
            z=inputs[p]=prev.old.phase(folder,dest,p)
            pins=chain.split(folder,dest,p)[-1]
            with tempfile.TemporaryDirectory() as control:
                assert pins==chain.split(CONTROL/"chain02",Path(control),p)[-1]
            sides,delays=observed(folder,pins,p,retry)
            bench=base.measurements(folder,p)
            z["traffic_with_output"]=z["traffic"]+sum(s[3] for s in sides.values())
            z["control_idle_polls"]=z.pop("idle_polls")
            for g,x in z["frames"].items():
                x["control_idle_polls"]=x.pop("idle_polls")
                x["output"]={k:t-bench[g][1] for k,t in delays[g].items()}
                assert x["first_d2"]==x["output"]["d2"]<x["output"]["drained"]<x["counts"]
        # In the normal run 973's earlier ACK hits the SRAM busy interval.
        # Accept only the observed 2-cycle stall; do not move the deadline.
        edge=base.measurements(folder,6)[973][6]+(5 if retry else 7)
        assert edge<=base.old.result(1228)["retire973"]
        output=base.report(dest,cpu,retire973=edge)
        inputs[6]["retire973"]=edge
    for p,z in inputs.items():
        native=output["phases"][p]
        z.update({k:native[k] for k in ("trace","intervals","latest","ack")})
        events,polls=view(cpu,p)
        z["queue"]=prev.queue(cpu,p)
        z["pair_check"]=pairs(cpu/f"s1-p{p}-c1",events)
        assert z["ack"]==z["queue"]["last_ack"]==events[-1][7]
        z["ack_delta"]={k:z["ack"]-base.old.result(k)["phases"][str(p)]["ack"] for k in (1228,1229,1230)}
        assert z["ack_delta"][1229]<0 and (retry or z["ack_delta"][1230]<0)
        ref=base.old.result(1230)["phases"][str(p)]
        control=view(CONTROL/"cpu04",p)[0]
        for g,x in z["frames"].items():
            check=native["frames"][g]
            x.update({k:check[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                "mask_on","write_offset","commit_delay","conflicts","hits","misses","display_line",
                "bg_mismatch","obj_mismatch","prg","apu")})
            assert not x["ack_shift"] and x["after_ack"]>0 and x["release"]<=35102
            before=ref["frames"][str(g)]
            for k in ("first_d1","first_d2","end_d2","commit_d2","release","ready","bg_mismatch","obj_mismatch"):
                assert json.loads(json.dumps(x[k]))==before[k],(k,g)
            x["ack_delta_1230"]=events[g-907][7]-control[g-907][7]
            assert x["dma_margin"]>x["new_poll_margin"]>0
    return inputs


def exercise(p,timer,tick,costs,normal,late):
    c,pins,_=linked.runtime(CONTROL/"chain02",p,timer,tick,Owner)
    c.costs=costs
    c.late,_=observed(late,pins,p,True)
    sides,_=observed(normal,pins,p,False)
    cases={}
    def test(delay,point,retries):
        records=[]
        for g in base.FRAMES:
            result=c.attempt(g,pins[g],sides,delay,point)
            assert c.sent==1 and c.retries==retries
            assert (c.admission[0]>2900)==bool(retries)
            assert c.admission[-1]<=7200
            assert len(c.admission)==retries+1
            assert v.word(c,c.ctx+84)==g-905
            assert v.word(c,c.symbols["issue1229"]+4)==g-905
            assert v.word(c,c.ctx+48)==(g-906)*65537
            records.append(result+[c.admission[0],c.admission[-1],c.stamp,c.prior_tail])
        steps,polls,e1,e0,d0,age,last,stamp,returned=zip(*records)
        cases[f"{delay}_{point}"]=dict(retries=retries,steps=sum(steps)+len(records)*retries,
              empty=sum(polls),E1=min(e1),E0=min(e0),D0=min(d0),first=max(age),last=max(last),
              timestamp=max(stamp),returned=max(returned))
        return cases[f"{delay}_{point}"]
    for delay in (0,256,512,768,1800,3000):
        for point in ("none","entry","cs","wake","early"):
            test(delay,point,int(delay>768))
    assert test(791,"entry",0)["first"]==2900
    assert test(792,"entry",1)["first"]==2901
    test(1024,"entry",1)
    assert test(3666,"entry",1)["last"]==7200
    negative={}
    for mode,code in (("cancel",2),("expire",1),("changed",5),("wrong",5),("short",5),
                      ("invalid",5),("bad_end",5),("busy",5),("spi_failed",5),("stop",2),
                      ("crc",5),("stale",5),("elapsed",1),("ambiguous",3),("moved_source",5)):
        for g in base.FRAMES:
            args=(3667,"elapsed") if mode=="elapsed" else (1800,mode)
            assert c.attempt(g,pins[g],sides,*args)==code
            if mode=="elapsed":assert c.admission==[5776,7201]
            assert c.sent==int(mode in ("stop","crc","stale","ambiguous"))
            c.cold()
        negative[mode]=len(base.FRAMES)
    # Also inspect the actual queue and the final CS time, not just the
    # guessed duty factor. The 65816 may not select the packet early.
    qcheck={}
    for cpu,source in (("cpu01",c.late),("cpu02",sides)):
        path=ROOT/cpu/f"s1-p{p}-c1"
        events=view(ROOT/cpu,p)[0]
        org=events[-6][2]-305881-base.measurements(CONTROL/"chain02",p)[970][1]
        queue=base.old.rows(path/"queue.log")
        lead={}
        for g,t,a,n,raw,u in source.values():
            if n==40:
                first=next(s for h,s,o,r,b in queue if h==g and r==0x6000 and b)
                lead[g]=first-org-u
                assert lead[g]>=3,(cpu,p,g,lead[g])
        qcheck[cpu]=lead
    initial=cases["768_entry"]
    old_edge=initial["E1"]-cycles(1697)+cycles(851)
    assert old_edge<0
    return dict(cases=cases,attempts=len(cases)*len(base.FRAMES),
                retries=sum(x["retries"] for x in cases.values())*len(base.FRAMES),
                negative_cold=negative,producer=c.produced,old_edge_best=old_edge,
                visible_after_cs=qcheck)


def validate_cpu(cpu,fault,stop):
    baseline=view(cpu,6)[0]
    for mode in ("stop","copy","identity"):
        path=fault/mode/"s1-p6-c1"
        assert (path/"error").read_text().endswith("CPU rejected 970")
        assert base.old.rows(path/"events")==baseline[:63]
        assert not any(x.startswith("970 ") for x in (path/"dma-events").read_text().splitlines())
    path=stop/"s1-p6-c1"
    assert (path/"error").read_text().endswith("CPU rejected 975")
    assert base.old.rows(path/"events")==baseline[:-1]
    writes=(path/"dma-events").read_text().splitlines()
    assert writes[-1].startswith("975 end ") and writes[-2].endswith("4 0 4 62")


def prelim():
    bind()
    costs=profile(ELF)
    assert costs=={op:(1710,942,2031,999 if op==208 else 993) for op in (225,224,208)}
    for i in ("01","02"):
        validate_cpu(ROOT/("cpu"+i),ROOT/("fault"+i),ROOT/("stop"+i))
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        prior=linked.prior
        prior.rows.ELF=CONTROL/"link01/candidate/image.elf"
        before=list(prior.rows.schedule())
        prior.rows.ELF=prior.sender.ELF=ELF
        assert before==list(prior.rows.schedule())
        assert set(prior.sender.packets(dest/"out"))=={(399,17,98,449)}
        assert (dest/"out").read_bytes()==(prev.P/"nes-window1218/output.txt").read_bytes()
    return costs


def diagnostics(cpu,p):
    events,polls=view(cpu,p)
    q=base.old.rows(cpu/f"s1-p{p}-c1/queue.log")
    final=events[-1]
    marks={}
    for row in (cpu/f"s1-p{p}-c1/dma-events").read_text().splitlines():
        g,op,t,line,*rest=row.split()
        if g=="975" and op in ("begin","end"):
            marks.setdefault(op,[]).append(int(t))
    assert len(marks["end"])==len(marks["begin"])==3
    assert marks["end"][-1]<final[6]<final[7]
    return dict(first_queue=next(t for g,t,op,a,b in q if g==975 and a==24576 and b),
        first_poll=polls[-1][6],dma=marks,shown=final[6],ack=final[7],
        intervals=(final[2]-events[0][2])//357368,latest=max(e[8] for e in events))


def before_anchor(c,p):
    # An independent lower bound on retiming the *preceding* two D0
    # frames. Omit the intervening firmware, D2 teardown and all IRQs.
    # The same physical driver cannot start both at the old pin times.
    with tempfile.TemporaryDirectory() as t:
        pins=chain.split(ROOT/"chain04",Path(t),p)[-1]
    head,pre,post,tail=c[208]
    wire=8*8*384000//11904
    minimum=2*(head+pre+wire+post)+tail
    available=[]
    ctrl=[]
    for g,bus in pins.items():
        i=prev.prefix_end(bus)
        for entry in bus[i+1:i+3]:
            assert len(entry[2])==8 and entry[2][0]==208
        available.append(cycles(bus[i+2][1]-bus[i][1])+1)
        ctrl.append(sum(cycles(e[0]-prev[1]) for prev,e in zip(bus[i:i+2],bus[i+1:i+3])))
        assert bus[i+2][3]==bus[i+1][3]
    assert minimum>max(available)
    single=head+pre+wire+post
    assert single>max(available)
    return dict(two_d0_minimum=minimum,trace_max=max(available),shortfall=minimum-max(available),
                old_caller_gap_clocks=ctrl,one_D0=single,equal_status=len(ctrl))


def report():
    costs=prelim()
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    out=prev.safeguards(ROOT/"guards01",root=ROOT,link="link03",fault="fault02",
                        board_stage=linked.stage,cpu="cpu02")
    out["cpu_rejected"].append("stop_during_final_oam")
    out["driver"]=dict(arm_clocks=["to_cs_low","cs_to_dma","completion_to_cs_high","return"],
                       clocks=costs,timer=timer,tick=tick)
    out["legacy_D1"]=base.old.digest(D1)
    out["normal"]=run_path(ROOT/"chain04",ROOT/"cpu02",False)
    out["retry"]=run_path(ROOT/"chain03",ROOT/"cpu01",True)
    out["foreground"]={}
    out["last_frame"]={}
    for p in (6,24):
        stats=exercise(p,timer,tick,costs,ROOT/"chain04",ROOT/"chain03")
        stats["before_anchor"]=before_anchor(costs,p)
        out["foreground"][p]=stats
        out["last_frame"][p]={k:diagnostics(cpu,p) for k,cpu in
            (("1230",CONTROL/"cpu04"),("normal",ROOT/"cpu02"),
             ("retry",ROOT/"cpu01"),("shorter_retry_cpu_only",ROOT/"cpu03"))}
    out["scope"]=(
        "907..975 continuous 65816, live game and shared pins 970..975, two schedules. "
        "cpu03 only tests 65816 sensitivity. Previous video generated by linked fallback planner "
        "from archived complete D1 inputs with a ready writer, rows cross-checked where live. "
        "Planner production time excluded from the foreground handoff. RUN checkpoints with "
        "previous BUILD and current prefix, ready guard, CPI3, linked driver profiled separately "
        "on quiescent registers. Timing starts at CS rise of the second empty D0 after D2. "
        "Assigned E1/E0 slots include setup and teardown. D0 gaps charge callback entry and "
        "return, not a repaced input driver. The preceding D0 pair cannot fit the old timeline. "
        "No claim of boot-to-ACK timing, full hardware recovery, pixel identity or physical FPS.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
