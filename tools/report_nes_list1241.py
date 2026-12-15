# SPDX-License-Identifier: MIT
"""Bound the new read port to the compiled board and the observed 65816 bus."""
from pathlib import Path
import json
import re
import sys
import tempfile

from build_nes_list1241 import stage
from check_nes_list1241 import stream, stimulus
from test_nes_list1241 import prepare
from report_nes_permit1239 import base, chain, r, RUN, bind
from report_nes_ppu1221 import area
from report_nes_list1240 import ROOT as PREV, rows, digest
from nes_test_candidates import screen, publication_sample

ROOT = PREV.parent/"nes-window1241"
CPU = ROOT/"cpu02"
LIVE = ROOT/"chain01"
CONTROL = RUN/"normal/chain04"


def feedback(p, live=LIVE, control=CONTROL):
    # Both sides include identical CPU, DMC, PSRAM, pad and input packet activity.
    with tempfile.TemporaryDirectory() as tmp:
        old, new = [chain.split(d, Path(tmp), p) for d in (control,live)]
    assert old == new
    a, before = r.together(control,p,old[-1])
    b, after = r.together(live,p,new[-1])
    assert a == b
    x,y = (base.groups(d,p) for d in (control,live))
    def fields(data,g):
        return [v for v in data[g] if v[0] in ("H","T","D","R","M","W")]
    for g in base.FRAMES:
        assert fields(x,g)==fields(y,g),g
    return dict(same_inputs=True, same_tiles=True, same_map=True,
                transactions=sum(map(len,b.values())),
                queue_shift={g:after[g]-before[g] for g in base.FRAMES})


def phase(p, cpu=CPU, live=LIVE, *, tail=False, control=CONTROL):
    folder = f"s1-p{p}-c1"
    now, ref = cpu/folder, PREV/"double05"/folder
    for name in ("events","dma-events","polls.txt","queue.log","oam-port"):
        assert (now/name).read_text()==(ref/name).read_text(), name
    accesses=rows(now/"access")
    if tail:
        for record in accesses:
            if record[3]==0x606c:
                assert record[2]==record[4]==1
                record[3]=0x6060
    assert accesses==rows(ref/"access")
    trace = (now/"list.log").read_text().splitlines()
    assert [s for s in trace if s.split()[1] not in ("K","O")]==(ref/"list.log").read_text().splitlines()
    keys = stream(cpu,p)
    events, polls = rows(now/"events"), rows(now/"polls.txt")
    assert len(polls)==len(events)
    sample = publication_sample(events)
    assert sample==(68,68)
    prior = base.old.result(1240)["results"]["double05"][str(p)]
    assert events[-1][7]==prior["final_ack"]
    log = (live/f"game-{p}.log").read_text()
    end = re.findall(r"^# LIST1241 +(\d+) +(\d+) +(\d+) +(\d+)",log,re.M)
    assert [int(z[0]) for z in end]==list(base.FRAMES)
    commit = {int(g):int(t) for g,t in re.findall(r"^# COMMIT1225 +(\d+) +(\d+)",log,re.M)}
    board = base.measurements(live,p)
    data = {}
    for g,n,last,first in (map(int,z) for z in end):
        event, poll = events[g-907], polls[g-907]
        _,origin,release,ready,seen,dma,ack,records,size,hits,misses,reads,writes,queued,conflicts,prg,apu = board[g]
        assert 0 < release <= 35102 and prg and reads and queued
        assert poll[0]==event[0]==g and poll[5]<ready-305881<=poll[6]
        assert seen==poll[6]+305881 and ack==event[7]-event[2]+305881
        start=[int(s.split()[2]) for s in trace if s.startswith(f"{g} K ")]
        assert seen<start[0]-event[2]+305881
        assert last==start[-1]-event[2]+305881+2
        assert len(keys[g])==n and seen<last<first==dma<ack<357364
        assert 0<commit[g]<=1024
        if g!=975:
            assert ack+commit[g]<board[g+1][1]-origin
        data[g]=dict(reads=n, release=release, first_positive_slack=seen-ready,
                     list_to_tile=first-last, line=event[8], ack=ack, commit=commit[g],
                     tile_bytes=size, conflicts=conflicts, prg=prg, apu=apu)
    return dict(sample=sample, latest=max(e[8] for e in events), ack=events[-1][7],
                ack_delta_1240=events[-1][7]-prior["final_ack"],
                ack_delta_1239=events[-1][7]-base.old.result(1239)["normal"][str(p)]["ack"],
                reads=sum(map(len,keys.values())), live=data, feedback=feedback(p,live,control))


def reject():
    d=ROOT/"slot01/s1-p6-c1"
    assert (d/"error").read_text().endswith("CPU rejected 970")
    assert [r[0] for r in rows(d/"events")]==list(range(907,970))
    assert not any(line.startswith("970 ") for line in (d/"dma-events").read_text().splitlines())
    writes=[addr for g,_,op,addr,_ in rows(d/"access") if g==970 and op==2]
    assert writes[-1]==0x606b and not set(writes).intersection({0x6062,0x6070,0x6071,0x6072,0x6073})
    def last(data):
        vals=dict(stream(data,6)[970])
        return [vals[a]+(vals[a+1]<<8) for a in (0x42800c,0x42808c)]
    bad=last(ROOT/"slot01")
    good=last(CPU)
    assert good[0]==good[1]==bad[0] and bad[1]==good[1]^16
    return dict(generation=970,normal=good,damaged=bad,dma=False,published=False,abort=hex(writes[-1]))


def report(guards):
    bind()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        prepare(ROOT/"fit01/inputs",wd/"board")
        for path in (wd/"board").rglob("*"):
            if path.is_file():
                assert digest(path)==digest(ROOT/"pre"/path.relative_to(wd/"board"))
        count=stimulus(CPU,wd/"slots.txt")
        vector=digest(wd/"slots.txt")
    markers={}
    for path,marker in ((guards/"vsim.log",f"PASS1241 screens=69 reads={count}"),
                        (guards/"guards/late.log","PASS1215 late 20 cold 42"),
                        (guards/"guards/guards.log","PASS1207 guards"),
                        (guards/"guards/stall.log","PASS1211 stall 401 records 4812 bytes"),
                        (guards/"guards/aborts.log","PASS1227 stop=28 direct=1 fallback=1"),
                        (LIVE/"abort.log","PASS1222 abort=7 restart=7")):
        log=path.read_text()
        assert marker in log and "** Fatal:" not in log, path
        markers[marker]=digest(path)
    test=(guards/"vsim.log").read_text()
    m=re.search(r"OAM1241 active=(\d+) hidden=(\d+) stale=(\d+)",test)
    active,hidden,stale=map(int,m.groups())
    assert active==968 and hidden==19
    oam=dict(active_bytes=4*active,hidden_bytes=4*hidden,stale_entries=stale)
    cost=area(ROOT/"fit01",stage,1238)
    inputs=ROOT/"fit01/inputs"
    original=PREV.parent/"nes-window1238/fit01/inputs"
    cost["changed_inputs"]={}
    for x in sorted(inputs.rglob("*")):
        if not x.is_file():
            continue
        rel=x.relative_to(inputs)
        if not (original/rel).exists() or digest(x)!=digest(original/rel):
            cost["changed_inputs"][rel.as_posix()]=digest(x)
    phases={p:phase(p) for p in (6,24)}
    for v in phases.values():
        assert v["reads"]==count
    return dict(area=cost, phases=phases, checks=markers, vector_sha256=vector,
                corrupt_slot=reject(), oam_ram=oam,
                nominal=screen({p:v["sample"] for p,v in phases.items()}),
                scope="69-screen 65816 replay and separate producer RAM stream. Live shared board 970..975 only, normal input. OAM tail and HDMA still modeled. No boot or physical FPS.",
                package_ready=False)


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(Path(sys.argv[2])),indent=2)+"\n").encode())
