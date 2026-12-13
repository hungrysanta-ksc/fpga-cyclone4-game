# SPDX-License-Identifier: MIT
"""Join the measured M4, two-clock RTL, and 65816 replays by generation."""
import argparse
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path

from report_nes_lease1185 import CLOCK, measures, rows
from test_nes_row1187 import ROOT, fixture


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def master(ticks):
    return math.ceil(ticks*CLOCK/84_000_000)


def limits(values):
    return [min(values),max(values)]


def earliest(source, events, lead):
    """Lower bound for a scan which waits for both checked E1 close and tile END."""
    with tempfile.TemporaryDirectory(prefix="release1188-") as temp:
        wd=Path(temp)
        fixture(wd,source,lead,events)
        lines=iter((wd/"frames").read_text().splitlines())
        times={}
        for _ in range(71):
            g,n,b,p,c=map(int,next(lines).split())
            for _ in range(n): next(lines)
            tiles=[int(next(lines).split()[-1]) for _ in range(b)]
            packets=[list(map(int,next(lines).split()[:2])) for _ in range(p)]
            for _ in range(c if p else 1): next(lines)
            if p:
                times[g+904]=(master(max(s+256*l for s,l in packets)),master(max(tiles,default=0)))
        return times


def report(old, new):
    baseline=json.loads((ROOT/"analysis/nes-row1187.json").read_text())
    sched=json.loads((new/"arm01/events.json").read_text())
    sched_old=json.loads((old/"arm02/events.json").read_text())
    assert [r[:1]+r[2:] for r in sched]==[r[:1]+r[2:] for r in sched_old]
    assert (new/"arm01/warm-wire.bin").read_bytes()==(old/"arm02/warm-wire.bin").read_bytes()
    instructions=[max(r[1] for r in sched_old if r[0]==g)-max(r[1] for r in sched if r[0]==g) for g in range(3,72)]
    result=dict(deadline=35102,first_generation=907,last_generation=975,
                last_event_instruction_savings=dict(total=sum(instructions),per_frame=limits(instructions)),
                arm_sha=digest(new/"arm01/planner.elf"),wire_sha=digest(new/"arm01/warm-wire.bin"),
                phases={})
    for i,lead in enumerate((6,24)):
        ph=f"phase{i+1}"
        ref=baseline["phase"][ph]["baseline1180"]
        old_cpu=baseline["phase"][ph]["shared_spi"]["ok"]
        times=earliest(old/"source03",sched,lead)
        ports=rows(new/f"sim01/port{i}.txt")
        checks=rows(new/f"sim01/durations{i}")
        assert len(ports)==len(checks)==69
        assert all(g==h and n==957 and stall>0 and raw<=end for (g,raw,n,stall),(h,end,reads,c) in zip(ports,checks))
        assert "PASS1187 71" in (new/f"sim01/phase{i}.log").read_text()
        r=[master(raw) for _,raw,_,_ in ports]
        v=[master(end) for _,end,_,_ in checks]
        assert all(v[j]>=max(times[g]) for j,(g,*_) in enumerate(checks))
        failures=[g for g,(e,t) in times.items() if max(e,t)>35102]
        p=result["phases"][ph]=dict(raw_reply_master=limits(r),verified_master=limits(v),
            raw_within=sum(t<=35102 for t in r),verified_within=sum(t<=35102 for t in v),
            external_reads=sum(row[2] for row in checks),external_read_range=limits([row[2] for row in checks]),
            last_raw_to_verified=limits([v1-r1 for r1,v1 in zip(r,v)]),
            late_before_scan=failures,close_or_tile_963=times[963],
            evidence={name:digest(new/f"sim01/{name}") for name in (f"journal{i}.txt",f"port{i}.txt")})
        for mode in ("ok","stopside"):
            cpu=new/f"cpu01-{mode}"/ph
            ev=rows(cpu/"events")
            stats=measures(ev)
            assert all(s[1]<s[1]+s[5]<s[2]<s[9]<s[3] and 225<=s[4]<=246 for s in ev)
            full=[s[0] for s in ev if s[8]]
            assert full==([] if mode=="ok" else [916,917])
            stats.update(latest_line=max(s[4] for s in ev),full=full,
                         sha=digest(cpu/"events"))
            if mode=="ok":
                stats.update(ack_gain_1180_ms=(ref["until_ack"]-stats["until_ack"])*1000/CLOCK,
                             ack_gain_1187_ms=(old_cpu["until_ack"]-stats["until_ack"])*1000/CLOCK)
            p[mode]=stats
    fit=new/"fit01/output_files"
    summary=(fit/"board.fit.summary").read_text()
    used,allowed=re.search(r"Total logic elements : ([\d,]+) / ([\d,]+)",summary).groups()
    m,k=re.search(r"; M9Ks\s*; (\d+) / (\d+)",(fit/"board.fit.rpt").read_text(errors="replace")).groups()
    assert "Fitter Status : Failed" in summary
    result["fit"]={"le":[int(used.replace(",","")),int(allowed.replace(",",""))],"m9k":[int(m),int(k)],"sta":None,"sha":digest(fit/"board.fit.rpt")}
    assert all("PASS1187 guard" in (new/f"sim01/guard{i}.log").read_text() for i in range(1,5))
    assert "PASS1188 compact" in (new/"compact02/test.log").read_text()
    result["compact_test_sha"]=digest(new/"compact02/test.log")
    result["guard_log_sha"]=[digest(new/f"sim01/guard{i}.log") for i in range(1,5)]
    result["fit"]["combinational"]=int(re.search(r"Total combinational functions : ([\d,]+)",summary)[1].replace(",",""))
    result["guards"]=["CRC-correct incorrect delta","STOP mid-scan","unsupported capture","expired source before final raw read","post-STOP full seed and verify","native query wins contention"]
    result["scope"]="Replay starts at first output SPI transaction. M4 instruction spacing at CPI 1, recorded contended ROM costs, pin-level external SRAM and periodic native query traffic. Raw reply is last checked source use, not the physical collector lease pulse. Mesen runs the 65816 using the verified journal and timing."
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("old","new","out"):p.add_argument(arg,type=Path)
    a=p.parse_args()
    a.out.write_bytes((json.dumps(report(a.old,a.new),indent=2)+"\n").encode())
