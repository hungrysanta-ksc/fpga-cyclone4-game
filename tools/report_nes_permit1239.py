# SPDX-License-Identifier: MIT
"""Verify the compact journal, conditional DMA permit and current FPS criterion."""
import json
import sys
import tempfile
from pathlib import Path
from statistics import median

import report_nes_rows1238 as rows
from report_nes_rows1238 import base, chain, r, old, bind, ELF, stage, negatives
from nes_test_candidates import check, screen, publication_sample, MIN_FPS, TARGET_FPS

PREV = rows.ROOT
ROOT = PREV.parent / "nes-window1239"
RUN = ROOT / "combined"
MODES = (("retry", "chain03", "cpu01", "cpu05"), ("normal", "chain04", "cpu02", "cpu06"))


def candidates(current):
    check()
    scores = {}
    def rank(label, source, samples):
        scores[label] = dict(source=source, **screen(samples))
    for n in (1236, 1237, 1238, 1239):
        data = current if n == 1239 else base.old.result(n)
        rank(str(n), "continuous 65816 replay with six live captures",
             {f"{mode}_{p}": (68, z["intervals"]) for mode, *_ in MODES for p, z in data[mode].items()})
        assert len(scores[str(n)]["runs"]) == 4
    # Historical fixed-grid results are for triage. Do not equate them
    # to the end-to-end ARM path or the later six-capture board test.
    def archived(name):
        return json.loads((Path(__file__).resolve().parents[1] / "analysis" / name).read_bytes())["phases"]
    rank("1196", "fixed capture, partial ARM costs",
         {p: (68, z["candidate"]["vblanks"]) for p, z in archived("nes-timing1196.json").items()})
    for mode in ("fixed", "earliest"):
        for name in ("raw1200", "slot1201"):
            entries = {p: z[mode][name] for p, z in archived("nes-throughput1202.json").items()}
            rank(name+"_"+mode, "1202 including ARM planner and shared SPI",
                 {p: (z["intervals"], z["vblanks"]) for p, z in entries.items()})
    return dict(minimum_fps=MIN_FPS, goal_fps=TARGET_FPS, tests=scores,
                candidates=[name for name, z in scores.items() if z["test_candidate"]],
                hardware_verified=False, package_ready=False,
                scope="Nominal display cadence only. Keep integrity, STOP, board and integration gates separate.")


def journal(cpu, p):
    d = cpu / f"s1-p{p}-c1"
    events, _ = r.view(cpu,p)
    timing = []
    start = length = None
    for g,t,op,addr,v in base.old.rows(d/"access"):
        if g != 971:
            continue
        if addr == 0x6069 and v:
            assert start is None
            start = t
        if addr == 0x410408:
            assert start is not None
            length = v
        if addr == 0x606a:
            assert v == 1 and op == 2
            timing.append((length, t-start))
            start = length = None
    assert start is None and timing[-1][0] == 0
    return dict(records=sum(n for n,t in timing), groups=len(timing),
                singles=sum(n==1 for n,t in timing), active=sum(t for n,t in timing),
                empty=timing[-1][1], retire=events[-5][3]-events[-5][2],
                two_record_median=median(t for n,t in timing if n==2),
                last_ack=events[-1][7])


def same_work(folder,cpu,ref,p):
    def fixture(folder):
        path=folder/f"s1-p{p}-c1"
        dma=[]
        for line in (path/"dma-events").read_text().splitlines():
            g,op,t,line,*shape=line.split()
            if op=="begin":
                dma.append((int(g),*map(int,shape)))
        return json.loads((path/"inputs.json").read_bytes()),base.old.rows(path/"sides.txt"),dma
    data=fixture(ref)
    assert fixture(folder/cpu)==fixture(ROOT/cpu)==data
    return dict(transfers=len(data[2]),bytes=sum(row[-1] for row in data[2]))


def permit(cpu,p):
    events,polls=r.view(cpu,p)
    ops={}
    for line in (cpu/f"s1-p{p}-c1/dma-events").read_text().splitlines():
        gen,k,*values=line.split()
        if k in ("begin","end"):
            ops.setdefault(int(gen),[]).append((k,*map(int,values)))
    result={}
    for e,poll in zip(events[-3:],polls[-3:],strict=True):
        g=e[0]
        m,end,t,_,a,last=ops[g]
        assert m[3]==0 and m[6]<=512 and t[3:6]==(4,1,24) and a[3:6]==(4,0,4)
        assert end[1]<t[1]<a[1]<last[1]<e[6]<e[7]
        assert e[8]<=246 and m[2] in (225,226)
        assert t[1]-m[1] <= 8*m[6]+1024
        assert poll[5]<poll[1]<=poll[6] and poll[5]==-1
        result[g]=dict(map_bytes=m[6],map_line=m[2],tile_line=t[2],
                       map_end_to_tile=t[1]-end[1],show=e[6],ack=e[7])
    return result


def probe(p):
    events,polls=r.view(ROOT/"probe03",p)
    assert polls[-1][1]==r.view(RUN/"cpu01",p)[1][-1][6]+7400
    assert 0<polls[-1][5]<polls[-1][1]<=polls[-1][6]
    # Lua asserts the actual $2137 read count after the first $606e
    # and before the first side DMA, including the one-miss case.
    assert events[:-2]==r.view(RUN/"cpu01",p)[0][:-2]
    return dict(beam_checks=[0,1,1],late_poll=polls[-1][5:],latest=max(x[8] for x in events))


def queue_edge(folder, cpu, p, data):
    # Check the last negative sample too. A successful first positive
    # read alone cannot detect a stale replay at the exact +3 edge.
    log=base.old.rows(folder/cpu/f"s1-p{p}-c1/queue.log")
    records={}
    for g in base.FRAMES:
        first=next(t for h,t,op,a,v in log if h==g and a==0x6000 and v)
        gap=data["frames"][g]["read_after_cs"]
        last=max(t for h,t,op,a,v in log if h==g and a==0x6000 and not v)
        assert gap+last-first<3<=gap
        records[g]=[gap+last-first,gap]
    return records


def feedback(folder, p):
    prior=PREV/"loop"/folder.name
    with tempfile.TemporaryDirectory() as temp:
        a,b=[chain.split(path,Path(temp),p) for path in (prior,folder)]
    before,retire=r.together(prior,p,a[-1])
    after,now=r.together(folder,p,b[-1])
    assert a==b and before==after
    first,second=base.groups(prior,p),base.groups(folder,p)
    def rows_for(data,g):
        return [x for x in data[g] if x[0] in ("H","T","D","R")]
    assert all(rows_for(first,g)==rows_for(second,g) for g in base.FRAMES)
    return dict(same_spi=True,same_production=True,queue_shift={g:now[g]-retire[g] for g in base.FRAMES})


def report():
    bind()
    out=r.prev.safeguards(PREV/"guards01",root=PREV,link="link01",fault="fault04",
                          board_stage=stage,cpu="cpu06",prefix=216,check_prefix=negatives)
    assert out["arm"]==base.old.digest(ELF)
    assert out["area"]==base.old.result(1238)["area"]
    out.update(reuse="1238 identical Quartus inputs, ARM and RTL guards",
               probe={p:probe(p) for p in (6,24)})
    out["cpu_rejected"].append("stop_during_final_oam")
    for mode,run,cpu,ref in MODES:
        tag=run[-2:]
        folder=RUN/"normal" if mode=="normal" else RUN
        for path in (ROOT,folder):
            old.validate_cpu(path/cpu,path/("fault"+tag),path/("stop"+tag))
        out[mode]=rows.path(mode,folder/run,folder/cpu,new_receiver=True)
        for p,z in out[mode].items():
            assert publication_sample(r.view(folder/cpu,p)[0])==(68,z["intervals"])
            z["same_work"]=same_work(folder,cpu,PREV/ref,p)
            z["feedback"]=feedback(folder/run,p)
            z["queue_edges"]=queue_edge(folder,cpu,p,z)
            z["journal971"]={k:journal(d,p) for k,d in
                             (("1238",PREV/ref),("compact",ROOT/cpu),("combined",folder/cpu))}
            a,b,c=z["journal971"].values()
            assert a["records"]==b["records"]==c["records"]
            assert c["groups"]<a["groups"] and c["active"]<a["active"] and c["retire"]<a["retire"]
            z["before"]=permit(ROOT/cpu,p)
            z["after"]=permit(folder/cpu,p)
            z["ack_delta"][1238]=z["ack"]-a["last_ack"]
            assert z["summary"]["read"]>=3 and z["summary"]["release"]<=35102
            assert z["summary"]["current"]==base.old.result(1238)[mode][str(p)]["summary"]["current"]
            assert z["ack"]==c["last_ack"] and z["ack"]<b["last_ack"]
    out["screen"]=candidates(out)
    out["selected"]=out["screen"]["tests"]["1239"]["test_candidate"] and all(
        max(z["ack_delta"][1236],z["ack_delta"][1238])<0
        for mode,*_ in MODES for z in out[mode].values())
    out["scope"]=("1238 with compact Mesen receiver and single-use early map permit. "
                  "907..975 replay, live NES and shared pins 970..975 only. "
                  "No production ROM integration, physical FPS or pixel equivalence.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
