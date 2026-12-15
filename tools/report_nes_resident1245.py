# SPDX-License-Identifier: MIT
"""Separate reset-vector replay, shared-port captures and recovery feedback."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import report_nes_restart1244 as prev
import report_nes_oam1242 as base
import arm_nes_resident1245 as m4
from build_nes_resident1245 import cart,contents,stage,program
from report_nes_oam1242 import P,digest,rows

ROOT=P/"nes-window1245"
BOARD=ROOT/"fit01/inputs"
BUS=ROOT/"bus01"
LINK=ROOT/"link11"
ARM=LINK/"candidate"
LIVE=ROOT/"chain03"


def recovery():
    menu=ROOT/"menu02"
    for action in ("resume","exit"):
        assert "PASS " in (menu/(action+".log")).read_text(errors="replace")
    dispatch=json.loads((menu/"dispatch.json").read_text())
    assert len(dispatch)==11 and [k for k,v in dispatch.items() if v[0]=="a000"]==["valid"]
    assert dispatch["late_stop"][2]==2
    spi=(BUS/"vsim.log").read_text()
    assert "ROM1245 reads=32768" in spi and "PASS1244 packets=112 bytes=3680 ack=3 exit=7 crc=1" in spi
    assert (BUS/"egress.tsv").read_text()==(prev.TEST/"stop-6/arrivals.tsv").read_text()
    delay=m4.check(ARM,BUS)
    image=cart(contents(BOARD))
    runs={}
    for mode in ("warm","damaged"):
        root=ROOT/(mode+"05")
        assert json.loads((root/"delay.json").read_text())==delay
        for fault in ("stop","limit","map","mirror"):
            for p in prev.LEADS:
                folder=root/f"{fault}-{p}"
                result=prev.segments(folder,rom=image)
                path=[r.split()[0] for r in (folder/"passes.log").read_text().splitlines()]
                cold=["8000","8028","8028"]
                assert path==cold+["9b60","a000","9b00","8028"]+(cold if mode=="damaged" else [])+["9b60","7e2000"]
                events=rows(folder/"events")
                assert base.publication_sample(events,screens=2)==(1,1)
                assert not any(g==909 and op==2 and a in [0x6062,*range(0x6070,0x6074)]
                               for g,t,op,a,v in rows(folder/"access"))
                with (folder/"budget685.csv").open() as f:
                    transfers=list(csv.DictReader(f))
                for data in transfers:
                    n,length,line=map(int,(data["bytes"],data["range"],data["line"]))
                    assert 225<=line<=252 and 0<=int(data["clock"])-int(data["latch_clock"])<3*1364
                    assert n==(length if line<=248 and length<=1536 else min(length,1152))
                result["early1536"]=sum(t["bytes"]=="1536" for t in transfers)
                result["direct_lines"]=[r[8] for r in events]
                runs[f"{mode}_{fault}_{p}"]=result
    assert len(runs)==16 and all(v["early1536"]==1 for v in runs.values())
    for k,v in runs.items():
        if k.startswith("warm"):
            assert v["first_poll"]<runs[k.replace("warm","damaged")]["first_poll"]<7600*160*21477272/2625000
    link=json.loads((LINK/"link.json").read_text())["candidate"]
    fw=ARM/"firmware.stm"
    assert link["sha"]==digest(fw) and fw.stat().st_size==link["bytes"]<=212992
    return dict(dispatch=dispatch,menu=["resume","exit request","SPI 7a","bus release"],runs=runs,
            link=link,arm=dict(elf=digest(ARM/"image.elf"),feedback=digest(BUS/"feedback.txt"),
            e0=116,e1=112,full=2,differential=1,delay=sum(delay),busy=7600,
            observed_stack=m4.stack(ARM,BUS),guards=["oversize","guard","crc","identity","coverage","onebank","partial","timeout"]))


def normal():
    base.bind()
    pages,oracle,h=base.load_pages(P)
    assert pages==oracle
    _,_,side=base.scene(P,oracle,h)
    cap=base.load(P/"nes-window1220/cap01/collected.txt")
    cpu={}
    for mode,folder,ref in (("normal","cpu03","cpu01"),("retry","retry03","retry01")):
        for p in prev.LEADS:
            key=f"s1-p{p}-c1"
            result,details=base.cpu_check(ROOT/folder,p,mode,side,cap,reset=True)
            old=prev.ROOT/ref/key
            now=ROOT/folder/key
            events=rows(now/"events")
            prior=rows(old/"events")
            assert result["sample"]==(68,68) and result["ack"]==prior[-1][7]
            result["first_line"]=events[0][8]
            result["first_shift"]=events[0][6]-prior[0][6]
            result["last_changed"]=max(r[0] for r,s in zip(events,prior) if r[6]!=s[6])
            result["events"]=digest(now/"events")
            for filename in ("events","access","list.log","queue.log","oam-port","dma-events","polls.txt"):
                def tail(path):
                    return [s for s in (path/filename).read_text().splitlines() if int(s.split()[0])>=970]
                assert tail(now)==tail(old),(filename,mode,p)
            cpu[f"{mode}_{p}"]=result
    return dict(cpu=cpu,nominal=base.screen({k:z["sample"] for k,z in cpu.items()}))


def driver():
    import arm_nes_rows1238 as a
    from hashlib import sha256
    reference=a.ELF
    counts={}
    try:
        for mode in ("normal","retry"):
            for p in prev.LEADS:
                a.ELF=reference
                schedule=a.predict(mode,p)
                a.ELF=(ARM/"image.elf").resolve()
                actual=a.predict(mode,p)
                assert actual==schedule and sorted(actual)==list(range(970,976))
                counts[f"{mode}_{p}"]=dict(pins=sum(map(len,actual.values())),
                    sha256=sha256(json.dumps(actual,sort_keys=True).encode()).hexdigest())
    finally:
        a.ELF=reference
        a.bind()
    return counts


def shared():
    before=base.LIVE
    base.LIVE=LIVE
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)/"pre"
        base.prepare(BOARD,folder)
        for f in folder.rglob("*"):
            if f.is_file():assert digest(f)==digest(ROOT/"pre3"/f.relative_to(folder))
    _,oracle,h=base.load_pages(P)
    _,_,side=base.scene(P,oracle,h)
    cap=base.load(P/"nes-window1220/cap01/collected.txt")
    checks={}
    for p in prev.LEADS:
        # The final six CPU bus traces were checked byte for byte in normal().
        _,d=base.cpu_check(ROOT/"cpu03",p,"normal",side,cap,reset=True)
        _,control=base.cpu_check(base.CPU,p,"normal",side,cap)
        assert all(d[g]==control[g] for g in range(970,976))
        z=base.shared(p,control)
        assert max(v["release"] for v in z["live"].values())<=35102
        checks[p]=z["live"]
    base.LIVE=before
    return checks


def report():
    data=normal()
    data.update(recovery(),driver=driver())
    area=base.area(ROOT/"fit01",stage,1244)
    area["changed_inputs"]={f.name:digest(f) for f in BOARD.glob("*") if f.suffix in (".sv",".hex")
                            if digest(f)!=digest(prev.ROOT/"fit03/inputs"/f.name)}
    assert set(area["changed_inputs"])=={"nes_sink_bus165.sv","sink-program.hex"}
    data.update(area=area,direct_bytes=len(program()[0]),rom_bytes=len(contents(BOARD)),
        shared=shared(),package_ready=False,
        scope="Normal 69 CPU frames at fixed input clocks after a 16-field startup offset. Shared 970-975 use the 1238 pin schedule, verified with this link. Recovery uses linked M4 entry and recorded packets, RTL feedback and 3-CPI paced CPU replay. Prior display history and first packet are fixtures. No live main-loop producer, SD restart or physical FPS.")
    return data


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
