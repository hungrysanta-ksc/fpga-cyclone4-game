# SPDX-License-Identifier: MIT
"""Reconcile the cold SPI test, both STOP epochs and the fixed-origin warm run."""
import csv,json
from pathlib import Path
from schedule_nes_overlap1251 import ROOT,W,pressure,HZ

def read(path):
    return json.loads((ROOT/path).read_text())

def ms(t):
    return round(1000*t/HZ,4)

def cold(path,reference_lines=None):
    marks={k:int(t) for k,_,t in map(str.split,(path/"switch.log").read_text().splitlines())}
    base=marks["second_stop"]
    lines=[]
    for g,count in ((970,100),(972,98)):
        folder=path/str(g)
        with (folder/"window.csv").open() as f:
            rows=list(csv.DictReader(f))
        assert [int(r["index"]) for r in rows if r["event"]=="ack"]==list(range(1,count+1))
        final=[r for r in rows if r["event"]=="ack" and r["op"]=="3"]
        shows=[r for r in rows if r["event"]=="reveal"]
        assert len(final)==len(shows)==2
        for r,a in zip(shows,final):
            assert r["g"]==a["g"] and int(r["clock"])<int(a["clock"])
            if reference_lines is None:
                assert 225<=int(r["line"])<=246
            else:
                assert int(r["line"])==reference_lines[len(lines)]
            lines.append([int(r["line"]),int(a["line"])])
        first=next(int(r["clock"]) for r in rows if r["event"]=="load")
        audit=folder/"overlap.txt"
        if audit.exists():
            start,poll,due=map(int,audit.read_text().split())
            assert start<=poll and max(poll,due)<=first
    result=dict(first_read_ms=ms(first-base),resume_ms=ms(marks["resume"]-base),
                publish_ack_lines=lines)
    if audit.exists():
        result.update(first_poll_ms=ms(poll-base),arm_ready_ms=ms(due-base))
    return result

def warm(lead,root=ROOT):
    def events(d):
        p=d/f"s1-p{lead}-c1/events"
        return [list(map(int,r.split())) for r in p.read_text().splitlines()]
    rows=events(root/"keys01")
    old=events(ROOT.parent/"nes-window1248/keys03")
    assert len(old)==len(rows)==69 and rows[-1][7]==old[-1][7]
    assert [r[0] for r in rows]==list(range(907,976))
    assert all(a[:3]==b[:3] and a[5]<a[7] and 225<=a[8]<=246 for a,b in zip(rows,old))
    assert all(round((b[5]-a[5])/357366)==1 for a,b in zip(rows,rows[1:]))
    return dict(intervals=len(rows)-1,max_line=max(r[8] for r in rows),
                first_ack=rows[0][7],last_ack=rows[-1][7],last_ack_delta=rows[-1][7]-old[-1][7])

def main():
    for page in (970,972):
        for name in ("arrivals.tsv","receipts.bin","wire.txt"):
            assert (ROOT/f"fast/{page}"/name).read_bytes()==(ROOT/f"ref/{page}"/name).read_bytes()
        def cost(key):
            return next(n for label,_,n in read(f"{key}/{page}/marks.json") if label=="first")
        assert cost("ref")-cost("fast")==261120
    assert (ROOT/"arm01/host.txt").read_bytes()==(ROOT/"fast/host.txt").read_bytes()==(ROOT/"ref/host.txt").read_bytes()
    assert (ROOT/"link-pins.json").read_bytes()==(ROOT.parent/"nes-window1249/link-pins.json").read_bytes()
    fat=read("fat.json")
    for key in ("ref","fast"):
        arm=fat[key]
        assert arm["mail"]==["7a00ff","7a07f801fe"] and arm["menu_crc32"]=="0xc014b571"
        assert not arm["warning"] and arm["receipts"]==198
    assert fat["ref"]["after_stop_insns"]-fat["fast"]["after_stop_insns"]==261120
    assert [r["restarted"] for r in fat["stop"]]==[True,True,False]
    report=dict(scope="Split RTL, linked Cortex-M4 and 65816 replay, no physical SD latency or BASE configuration.",
                model="84 MHz CPI 3, SPI 2.625 MHz, first cold capture 970 reused as input allowance, one field alignment",
                candidate=read("link02/link.json")["candidate"],irq=read("irq.json"),fat=fat,
                faults=read("fault.json"),unchanged_spi=list(read("link-pins.json")),phases={})
    for lead in (6,24):
        cases={m:cold(ROOT/f"chain01/{m}-{lead}") for m in ("serial","overlap","fast")}
        assert cases["fast"]["first_read_ms"]<cases["overlap"]["first_read_ms"]<cases["serial"]["first_read_ms"]
        assert cases["fast"]["resume_ms"]<cases["serial"]["resume_ms"]
        report["phases"][lead]=dict(spi=pressure(lead),previous_without_spi=cold(W/f"chain02/{lead}"),
                                  controlled=cases,warm=warm(lead))
        print(lead,report["phases"][lead])
    Path("analysis/nes-window1251.json").write_bytes((json.dumps(report,indent=2)+"\n").encode())

if __name__=="__main__":
    main()
