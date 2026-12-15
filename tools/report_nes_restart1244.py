# SPDX-License-Identifier: MIT
"""Keep the CPU timing trace, shared run, M4 feedback and menu scopes separate."""
import csv
import json
from pathlib import Path
import sys

import report_nes_oam1242 as base
import report_nes_recover1243 as old
from build_nes_warm1244 import stage
from arm_nes_restart1244 import execute
from pace_nes_restart1244 import schedule
from report_nes_oam1242 import P, digest

ROOT=P/"nes-window1244"
TEST=ROOT/"segment02"
LEADS=(6,24)


def segments(path,mode="test",*,rom=None):
    data=bytes.fromhex((ROOT/"fit03/inputs/sink-program.hex").read_text())
    result=json.loads((path/"result.json").read_text())
    assert result["passed"] and result["commits"]==3 and result["vram_DMA_B"]==18016
    for file in ("arrivals.tsv","receipts.bin"):
        assert digest(path/file)==digest(TEST/"stop-6"/file)
    if rom is not None:
        assert (path/"test.sfc").read_bytes()==rom
    elif mode=="test":
        assert digest(path/"test.sfc")==digest(old.REF/"test.sfc")
    else:
        assert (path/"test.sfc").read_bytes()[:len(data)]==data
        if mode!="cold":
            markers=[l.split()[0] for l in (path/"passes.log").read_text().splitlines()]
            retry=["8000","8028","8028"] if mode=="damaged" else []
            assert markers==["9b00","8028",*retry,"7e2000"]
    seq=(path/"switch.log").read_text().splitlines()
    assert [s.split()[0] for s in seq]=="abort blank hdma_off stop stop released busy busy empty released entry".split()
    times=[int(s.split()[2]) for s in seq]
    with (path/"window.csv").open() as f:
        trace=list(csv.DictReader(f))
    ack=[e for e in trace if e["event"]=="ack"]
    assert len(ack)==112 and [int(e["index"]) for e in ack if e["value"]=="1"]==[47,94,112]
    assert all(e["value"] in ("0","1") for e in ack)
    show=[]
    for g,frame in zip([909,910,911],result["frames"],strict=True):
        assert digest(path/f"frame-{g}.rgb")==digest(old.CLEAN/f"frame-{g}.rgb")
        reveal,=[e for e in trace if e["g"]==str(g) and e["event"]=="reveal"]
        final,=[e for e in ack if e["g"]==str(g) and e["value"]=="1"]
        assert frame["generation"]==g and 225<=int(reveal["line"])<=246
        assert frame["ACK_masterclock"]==int(final["clock"])>int(reveal["clock"])>frame["final_ready_masterclock"]
        show.append([g,int(reveal["line"]),int(reveal["clock"]),frame["ACK_masterclock"]])
    return dict(first_poll=result["first_packet_poll_masterclock"]-times[-1],
                abort_to_show=show[0][2]-times[0],displays=show,sha256=digest(path/"window.csv"))


def normal():
    base.bind()
    base.CPU=ROOT/"cpu01"
    base.LIVE=ROOT/"chain01"
    pages,oracle,h=base.load_pages(P)
    assert pages==oracle
    _,_,side=base.scene(P,oracle,h)
    cap=base.load(P/"nes-window1220/cap01/collected.txt")
    cpu={}
    shared={}
    for mode,folder,ref in (("normal","cpu01","cpu03"),("retry","retry01","retry01")):
        for p in LEADS:
            key=f"s1-p{p}-c1"
            for name in ("access","events","dma-events","oam-port","queue.log","list.log"):
                assert digest(ROOT/folder/key/name)==digest(base.ROOT/ref/key/name), (folder,key,name)
            r,d=base.cpu_check(ROOT/folder,p,mode,side,cap)
            cpu[f"{mode}_{p}"]=r
            if mode=="normal":
                z=base.shared(p,d)
                assert max(v["release"] for v in z["live"].values())<=35102
                shared[p]=z["live"]
    return dict(cpu=cpu,shared_fit01=shared,nominal=base.screen({k:v["sample"] for k,v in cpu.items()}))


def report(bus,menu):
    before={p:old.recover(old.TEST/f"stop-{p}","stop") for p in LEADS}
    old.REF=ROOT/"test01/stop-6"
    cases={}
    segmented={}
    for p in LEADS:
        for mode in ("stop","limit","mirror","map","reblock"):
            key=f"{mode}-{p}"
            cases[key]=old.recover(ROOT/"test01"/key,mode)
            if mode!="reblock":
                segmented[key]=segments(TEST/key)
                assert segmented[key]["first_poll"]==cases[key]["entry_to_poll"]<before[p]["entry_to_poll"]
    negative={}
    for p in LEADS:
        bad=ROOT/"test01"/f"stale-{p}"
        r=json.loads((bad/"result.json").read_text())
        assert r["commits"]==2 and r["last_status"]==224 and not (bad/"frame-911.rgb").exists()
        assert digest(bad/"test.sfc")==digest(old.REF/"test.sfc")
        negative[p]=r["last_status"]
    arm=ROOT/"arm04"
    for fault in ("crc","identity","coverage","guard"):
        execute(arm,negative=fault)
    assert "PASS1244 packets=112 bytes=3680 ack=3 exit=7 crc=1" in (bus/"vsim.log").read_text()
    assert (bus/"egress.tsv").read_text()==(TEST/"stop-6/arrivals.tsv").read_text()
    replies=[bytes.fromhex(s) for s in (bus/"feedback.txt").read_text().splitlines()]
    wire,_=execute(arm,replies)
    assert len(replies)==116 and len(wire)==228
    assert wire==[bytes.fromhex(s.split(" ",1)[1]) for s in (arm/"wire.txt").read_text().splitlines()]
    clocks=schedule(arm,bus)
    paced={}
    for mode in ("cold","warm","damaged"):
        wd=ROOT/(mode+"02")
        assert json.loads((wd/"delay.json").read_text())==clocks
        paced[mode]={k:segments(wd/k,mode) for k in segmented}
    for k in segmented:
        a,b,c=[paced[m][k] for m in ("warm","cold","damaged")]
        assert a["first_poll"]<b["first_poll"]<c["first_poll"]<7600*160*21477272/2625000
        assert a["abort_to_show"]<b["abort_to_show"] and a["displays"][-1][-1]<b["displays"][-1][-1]
    for action in ("resume","exit"):
        assert "PASS " in (menu/(action+".log")).read_text(errors="replace")
    for addr in (0x2000,0x2b00,0x367f):
        assert (menu/f"stamp-{addr}").read_text().splitlines()[-1].startswith("8106 ")
    board=ROOT/"fit03/inputs"
    for name in ("nes_sink_spi165","nes_sink_bus165","nes_sink_bridge165","nes_screen_status151"):
        assert digest(board/(name+".sv"))==digest(ROOT/"fit02/inputs"/(name+".sv"))
    area=base.area(ROOT/"fit03",stage,1242)
    area["changed_inputs"]={f.name:digest(f) for f in board.glob("*") if f.name.endswith((".sv",".hex"))
                            if digest(f)!=digest(base.ROOT/"fit02/inputs"/f.name)}
    return dict(**normal(),before=before,cases=cases,segmented=segmented,stale=negative,area=area,
        board_recovery=paced,menu=["resume","exit request","SPI 7a response","bus release"],
        test_decoder_faults=[0x2000,0x2b00,0x367f],
        transport=dict(arm=digest(arm/"test.elf"),e0=digest(bus/"feedback.txt"),reads=digest(bus/"egress.tsv"),
            e1_packets=112,tiles=3680,valid_replies=116,busy_repetitions=7600,delay_sum=sum(clocks)),
        package_ready=False,
        scope="M4 and FPGA trace feedback, then paced Mesen replay at 3 CPI. Scripted handoff, cached WRAM fixture, auxiliary direct ROM, no SD boot or physical FPS. Normal 69 CPU frames plus six live shared frames on fit01. Final sink and recovery ROM on fit03.")


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(*map(Path,sys.argv[2:4])),indent=2)+"\n").encode())
