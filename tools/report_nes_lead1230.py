# SPDX-License-Identifier: MIT
"""Audit 1230 against 1229 and the pre-regression 1228 ACKs."""
from pathlib import Path
import binascii,json,struct,sys
import report_nes_issue1229 as linked
from report_nes_issue1229 import base,prev,v
from replay_nes_lead1230 import ROOT,PRIOR
from test_nes_lead1230 import ELF


class Loop(linked.Loop):
    # These errors have to fail before the first E1 or any other SPI.
    bad=("busy","wrong_source","uninitialized","error","guard_denied","spi_failed")

    def prepare(self,job,w,g,point):
        super().prepare(job,w,g,point)
        if point=="busy":self.uc.mem_write(w+22,struct.pack("<H",g-908))
        if point=="wrong_source":self.uc.mem_write(job+10,struct.pack("<H",g-970))
        if point=="uninitialized":self.uc.mem_write(w+35,b"\0")
        if point=="error":self.uc.mem_write(w+34,b"\1")

        # Leave the main loop serviceable, but reject the window guard or
        # fail the low-level transfer. Do not count an E1 or poll for credit.
        if point in ("guard_denied","spi_failed"):
            v.write(self,w+(8 if point=="guard_denied" else 4),(self.guard-8)|1)
        if point=="wrap":
            self.uc.mem_write(w+20,b"\xff"*4)
            self.uc.mem_write(job+4,struct.pack("<IH",0x81fe4321,0xfffd))

    def expected_count(self,g):
        return 0 if self.point=="wrap" else super().expected_count(g)

    def expected_failure(self,point):
        if point in self.bad:return 0
        return super().expected_failure(point)


def wrap(c,g,bus,sides):
    # Independent reference vector, including the high serial bytes and a
    # credit wrap. Exercise a different scroll for each captured checkpoint.
    c.scroll[g]=bytes(((j*17+g)&255) for j in range(21))
    body=struct.pack("<BBHIHHHH",2,5,65535,0x81fe4321,0xfffd,0,21,0)+c.scroll[g]
    tx=b"\xe1"+body
    tx+=struct.pack(">H",binascii.crc_hqx(tx,65535))
    ack=bytes([247,2])+bytes(4)+bytes([0,2])+body[2:10]+b"\x65\x9a"
    reply=b"\0"+ack+bytes([v.crc(ack,8)])
    check={t:(h,t,a,n,tx if n==40 else reply,u) for h,t,a,n,_,u in sides.values() if h==g}
    return c.attempt(g,bus,check,768,"wrap")[2]


def stress(folder,p,timer,tick):
    stats=linked.stress(folder,p,timer,tick)
    c,pins,sides=linked.runtime(folder,p,timer,tick,Loop)
    for mode in Loop.bad:
        for g in base.FRAMES:
            code=c.attempt(g,pins[g],sides,768,mode)
            assert code==(2 if mode=="guard_denied" else 5) and not c.margin
            if mode in ("guard_denied","spi_failed"):
                assert v.word(c,c.ctx+28+20)==(g-907)*65537
        stats["rejected"][mode]=len(base.FRAMES)
    extra=[c.attempt(g,pins[g],sides,1024,"entry")[2] for g in base.FRAMES]
    stats["entry_1024"]=min(extra)
    assert stats["entry_1024"]>0 and stats["entry_1024"]+256==stats["slack"]["E1"]
    vectors=[wrap(c,g,pins[g],sides) for g in base.FRAMES]
    assert min(vectors)>0
    stats["wrap_vectors"]=len(vectors)
    return stats


def view(root,phase):
    d=root/f"s1-p{phase}-c1"
    events=base.old.rows(d/"events")
    polls=base.old.rows(d/"polls.txt")
    assert [x[0] for x in events]==[x[0] for x in polls]==list(range(907,976))
    assert all(225<=x[8]<=246 and x[6]<x[7] for x in events)
    assert all(a[2]+357368==b[2] for a,b in zip(events,events[1:]))
    return events,polls


def pairs(path,events):
    # Verify each channel's observed A-bus completion. Only the exact
    # tile/OAM shape with sufficient line budget may return a permit.
    groups={}
    for row in (path/"dma-events").read_text().splitlines():
        gen,op,*fields=row.split()
        if op in ("begin","end","show"):
            groups.setdefault(int(gen),[]).append((op,*map(int,fields)))
    saved=[]
    for g,_,_,_,first,last,shown,ack,*_ in events:
        items=groups[g]
        assert items[-1][:2]==("show",shown)
        starts=items[:-1:2]
        ends=items[1:-1:2]
        assert starts[0][1]==first and starts[-1][1]==last
        for a,b in zip(starts,ends,strict=True):
            assert a[0]=="begin" and b[0]=="end" and a[3]==b[3]
            assert a[1]<b[1]<shown<ack
        assert starts[0][3:6]==(0,4,22)
        if [s[3:6] for s in starts[1:]]!=[(4,1,24),(4,0,4)]:continue
        budget=8*(starts[1][6]+starts[2][6])+2*416+640
        cutoff=245-(budget+1323)//1324
        if cutoff<=225:continue
        elapsed=shown-starts[1][1]
        assert elapsed<budget
        saved.append((g,budget-elapsed))
    assert all(g in dict(saved) for g in (973,974,975))
    return dict(pairs=len(saved),min_budget_after_strobe=min(x[1] for x in saved))


def controls(phase):
    data={}
    for name in ("cpu01","cpu02","cpu03","cpu04","late01"):
        events,polls=view(ROOT/name,phase)
        data[name]=dict(ack=events[-1][7],latest=max(x[8] for x in events),
                        poll971=polls[-5][6],last_negative=polls[-5][5],
                        ready971=polls[-5][1],ack971=events[-5][7])
    # Move the status read, not the transfer or publication, in these
    # groups. Compare all 69 entries of the preceding proposal.
    events,polls=view(ROOT/"cpu04",phase)
    assert events==view(ROOT/"cpu03",phase)[0]
    transfers=Path(f"s1-p{phase}-c1")/"dma-events"
    assert (ROOT/"cpu03"/transfers).read_bytes()==(ROOT/"cpu04"/transfers).read_bytes()
    assert data["late01"]["ready971"]==data["cpu04"]["ready971"]+256
    if phase==6:
        assert data["late01"]["last_negative"]==data["cpu04"]["poll971"]
        assert data["late01"]["poll971"]>data["late01"]["last_negative"]
    return data


def report(folder):
    linked.ELF=ELF
    cpu=ROOT/"cpu04"
    out=linked.report(folder,cpu,ROOT/"guards01",root=ROOT,link="link01",receiver=cpu.name,exercise=stress)
    stop=ROOT/"stop01/s1-p6-c1"
    assert (stop/"error").read_text().endswith("CPU rejected 975")
    assert base.old.rows(stop/"events")==view(cpu,6)[0][:-1]
    writes=(stop/"dma-events").read_text().splitlines()
    assert writes[-1].startswith("975 end ") and writes[-2].endswith("4 0 4 62")
    out["cpu_rejected"].append("stop_during_final_oam")
    ref=base.old.result(1229)
    for p,z in out["phases"].items():
        events,polls=view(cpu,p)
        name=f"s1-p{p}-c1"
        assert z["intervals"]==68 and z["latest"]<=246 and z["ack"]==events[-1][7]
        z["pair_check"]=pairs(cpu/name,events)
        z["controls"]=controls(p)
        before=ref["phases"][str(p)]
        z["ack_delta"]["1229"]=z["ack"]-before["ack"]
        assert max(z["ack_delta"].values())<0
        assert z["loop"]["slack"]["E1"]>before["loop"]["slack"]["E1"]
        assert z["loop"]["runs"]==before["loop"]["runs"]
        baseline=view(PRIOR/"cpu03",p)[0]
        for g,x in z["frames"].items():
            prev_frame=before["frames"][str(g)]
            x["poll_delta_1229"]=x["new_poll_margin"]-prev_frame["new_poll_margin"]
            x["ack_delta_1229"]=events[g-907][7]-baseline[g-907][7]
            assert x["ready"]==prev_frame["ready"] and x["release"]==prev_frame["release"]
            # Log parser yields (line, dot) tuples, JSON arrays in 1229.
            for key in ("bg_mismatch","obj_mismatch"):
                assert json.loads(json.dumps(x[key]))==prev_frame[key]
            assert x["dma_margin"]>x["new_poll_margin"]>=0
            if g>=974:assert x["ack_delta_1229"]<0
    assert out["phases"][6]["frames"][971]["poll_delta_1229"]>0
    return out


if __name__=="__main__":
    result=report(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
