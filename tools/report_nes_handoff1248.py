# SPDX-License-Identifier: MIT
"""Separate reruns, matching traces and the bounded difference between SPI schedules."""
import json,re,hashlib
from pathlib import Path
import report_nes_resume1247 as prev
from bridge_nes_resume1247 import cart,contents

W=Path("../probes/nes-window1248")
def read(p):return p.read_text(errors="replace")
def load(p):return json.loads(read(p))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def board():
    o=W/"fit02/output_files"
    assert "Full Compilation was successful. 0 errors, 284 warnings" in read(W/"fit02/compile.log")
    f=read(o/"board.fit.rpt")
    assert "960 / 963" in f and "56 / 56" in f and "15,242 / 15,408" in read(o/"board.fit.summary")
    sta=read(o/"board.sta.rpt")
    assert re.search(r"Worst-case Slack\s+; 0.406\s+; 0.144\s+; 0.677\s+; 0.461",sta)
    assert not re.search(r"Slack : -",read(o/"board.sta.summary"))
    assert cart(contents(W/"fit02/inputs"))==cart(contents(prev.W/"pre02"))
    return dict(le=15242,lab=960,m9k=56,setup_ns=0.406,hold_ns=0.144,recovery_ns=0.677,
                removal_ns=0.461,warnings=284,external_io_closed=False,fit=sha(o/"board.fit.summary"),
                sta=sha(o/"board.sta.summary"),rom=sha(W/"fit02/inputs/sink-program.hex"))

def recovery():
    fw=load(W/"link08/link.json")["candidate"]
    assert fw["bytes"]==212984 and fw["free"]==8 and sha(W/"link08/candidate/firmware.stm")==fw["sha"]
    loop=load(W/"link08/loop.json")
    assert loop["menu"]==65536 and loop["margin"]>0 and loop["blocks"]==34
    bus=W/"bus02"
    log=read(bus/"vsim.log")
    for line in ("ROM1245 reads=32768","PASS1248 proof=8192 direct=907 records=20",
                 "PASS1244 packets=98 bytes=3408 ack=2 exit=7 crc=1"):
        assert line in log
    assert "Fatal:" not in log
    for path in ("wire.txt","arrivals.tsv","receipts.bin","expected.txt"):
        assert (W/"test02"/path).read_bytes()==(W/"test08"/path).read_bytes()
    assert read(W/"test08/arrivals.tsv")==read(bus/"egress.tsv")
    fb=[bytes.fromhex(x) for x in read(bus/"feedback.txt").splitlines()]
    assert [x[2] for x in fb[-3:]]==[2,10,2] and fb[-2][3:19]==fb[-3][3:19]
    assert [x[6] for x in fb[-3:]]==[97,97,98] and fb[-1][7]==0
    for fault in ("crc","stop","stale"):assert "blocked "+fault in read(W/"test08.log")
    faults=load(W/"fault.json")
    assert len(faults)==8
    a=load(W/"continuation0.json")
    assert a==load(W/"continuation1.json") and len(a)==69
    for g,i,data in a:
        assert i==g-809 and bytes.fromhex(data)==(W.parent/f"nes-delta231/test07/frame{g}.metadata").read_bytes()[5152:5173]
    return dict(link=fw,loop=loop,proof_bytes=8192,feedback=sha(bus/"feedback.txt"),
                e0_flags=[2,10,2],e1=98,exit_crc=load(W/"test08/result.json")["menu_crc"],
                blocked=["crc","stop","stale"],faults=faults,continuous_arm_scroll_matches=[69,69])

def phase(p):
    # The same ROM and input queue drive the 69-frame migration replay.
    leaf=f"s1-p{p}-c1"
    wd=W/"keys03"/leaf
    assert sha(wd/"events")==sha(prev.W/"keys10"/leaf/"events")
    normal=prev.direct("normal",p)
    assert normal["latest_line"]<=246 and normal["ack_delta"]<0
    normal.pop("driver_delta")
    log=read(W/f"chain02/game-{p}.log")
    assert "PASS1223 game CHAIN1225" in log and "Errors: 0," in log and "Fatal:" not in log
    def events(name):
        return [list(map(int,x.split()[2:])) for x in log.splitlines() if x.startswith("# "+name+" ")]
    chain=events("CHAIN1225")
    reference=prev.shared(p)
    assert [r[0] for r in chain]==list(reference)
    starts={}
    for g,t,release,ready,poll,first,ack,*_ in chain:
        starts[g]=t
        ref=reference[g]
        assert release==ref["release"]<=35102 and ack==ref["ack_from_raster"]
        assert poll-ready==ref["ready_to_poll"]>=0
    # Compare the pin reservation actually run by Questa to the last ARM link.
    # This is not a second RTL replay. Check every corresponding D0 against
    # its own block's offer, including negative samples.
    pins=load(W/"link-pins.json")[f"normal{p}"]["pins"]
    records=read(W/f"chain02/game-{p}.txt").splitlines()
    offers={k:t for t,k,n,g in events("OFFER1234")}
    samples={t:(k,hit) for t,k,n,hit in events("SAMPLE1234")}
    margins=[];shift=[];previous=0
    for g,t in starts.items():
        io=[list(map(int,x.split()[1:])) for x in records if x.startswith(f"I {g} ")]
        for (_,token,cmd,n,start,end,_),(op,at) in zip(io[-18:],pins[str(g)],strict=True):
            assert op==cmd
            delta=at+t-start
            shift.append(delta)
            assert start+delta>=previous
            previous=end+delta
            if cmd==208:
                k,hit=samples[start+303]
                if k in offers:
                    diff=start+303+delta-offers[k]
                    assert (diff>=0)==bool(hit)
                    margins.append(abs(diff))
    assert len(shift)==108 and -3<=min(shift)<=max(shift)<=0
    return dict(cpu=normal,shared=reference,rtl_log=sha(W/f"chain02/game-{p}.log"),
                final_link_start_delta=[min(shift),max(shift)],d0_margin=min(margins),samples=len(margins))

if __name__=="__main__":
    report=dict(board=board(),recovery=recovery(),phases={p:phase(p) for p in (6,24)},
        package_ready=False,scope=[
        "The ARM continuation transforms recorded captures. Six captures use live RTL input words. 69 scroll values are checked, not 69 full-rendered images.",
        "The 65816 replay models the grant. The separate RTL test models CPU reads, four-cycle SRAM and captured row inputs.",
        "The shared NES core run covers 970-975 with the first link reservations. The last link is checked against those samples, not substituted for the run.",
        "No physical SD, IRQ stack bound, pin timing closure, cold live capture deadline or sustained hardware FPS."])
    Path("analysis/nes-window1248.json").write_text(json.dumps(report,indent=2)+"\n")
