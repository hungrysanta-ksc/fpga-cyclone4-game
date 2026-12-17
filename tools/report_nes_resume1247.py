# SPDX-License-Identifier: MIT
"""Keep cold, migration, normalized direct and concurrent RTL evidence distinct."""
import csv
import json
from pathlib import Path
import sys

from bridge_nes_resume1247 import cart, contents, install, bridge, ENTRY
from report_nes_oam1242 import digest, publication_sample, rows, P

W=P/"nes-window1247"
OLD=P/"nes-window1246"


def load(f):
    return json.loads(f.read_text())


def cold():
    arm=load(W/"link07/link.json")["candidate"]
    fw=W/"link07/candidate"
    assert digest(fw/"firmware.stm")==arm["sha"]
    assert arm["bytes"]+arm["free"]==212992 and arm["free"]>=0
    arm["elf"]=digest(fw/"image.elf")
    src=W/"run07"
    for f in ("wire.txt","arrivals.tsv","expected.txt","receipts.bin"):
        assert (W/"run01"/f).read_bytes()==(src/f).read_bytes()
    bus=W/"bus01"
    log=(bus/"vsim.log").read_text(errors="replace")
    for s in ("PASS1246 cold=3 deferred=1 direct_control_pending=1",
              "GUARD1246 blocked_stop=1 wrong_generation=1",
              "PASS1244 packets=146 bytes=5184 ack=3 exit=7 crc=1","ROM1245 reads=32768"):
        assert s in log
    assert "Fatal:" not in log and len((bus/"feedback.txt").read_text().splitlines())==151
    assert (bus/"egress.tsv").read_text()==(src/"arrivals.tsv").read_text()
    transfer=load(src/"trial.json")
    before=load(OLD/"run06/trial.json")
    loop=load(W/"loop.json")
    assert loop["frames"]==3 and transfer["d2"]==loop["blocks"]==before["d2"]==51
    assert transfer["e1"]==146 and transfer["file_bytes"]==393232+3*512+32
    assert loop["mail"]==transfer["menu_mail"] and loop["menu"]==65536 and loop["margin"]>0
    assert loop["loader"]==["nes_menu_classify076","nes_return_copy_menu"]
    faults=load(W/"fault.json")
    assert set(faults)=={"status","crc","rom","short","stale","abort","ack","sram"}
    assert faults["stale"]==dict(E1=48,D2=34)
    receipts=(src/"receipts.bin").read_bytes()
    assert len(receipts)==146*12
    assert [i//12+1 for i in range(0,len(receipts),12) if receipts[i]==1]==[48,97,146]
    recovery={}
    for lead in (6,24):
        wd=W/f"cpu07/stop-{lead}"
        assert (wd/"receipts.bin").read_bytes()==receipts
        r=load(wd/"result.json")
        assert r["passed"] and r["commits"]==3 and r["vram_DMA_B"]==22848
        with (wd/"window.csv").open() as f:
            frames=[dict(field=int(e["frame"]),line=int(e["line"]),clock=int(e["clock"]))
                    for e in csv.DictReader(f) if e["event"]=="reveal"]
        assert len(frames)==3
        for t,frame in zip(r["frames"],frames,strict=True):
            frame["ack"]=t["ACK_masterclock"]
            assert frame["clock"]<frame["ack"] and 225<=frame["line"]<=246
        recovery[lead]=frames
    return dict(arm=arm,loop=loop,guards=faults,original=before,transfer=transfer,
                egress_sha=digest(bus/"egress.tsv"),feedback_sha=digest(bus/"feedback.txt"),
                full_control=recovery)


def transitions():
    rom=install(cart(contents(OLD/"fit02/inputs")))
    assert rom==cart(contents(W/"pre02"))
    result=dict(rom_bytes=len(contents(W/"pre02")),bridge_bytes=len(bridge()),
                free=0xa800-ENTRY-len(bridge()),rom_sha=digest(W/"pre02/sink-program.hex"))
    for p in (6,24):
        for mode in ("normal","revoke","stop"):
            wd=W/f"abort02/{p}-{mode}"
            steps=[s.split() for s in (wd/"switch.log").read_text().splitlines()]
            assert [s[0] for s in steps]==["abort","blank","hdma_off","stop","stop","released",
                "busy","busy","empty","released","entry","grant","verify"]+(
                ["second_stop"] if mode=="stop" else [])+["resume" if mode=="normal" else "fallback"]
            assert (wd/"receipts.bin").read_bytes()==(W/"run07/receipts.bin").read_bytes()[:97*12]
            result[f"{p}-{mode}"]=dict(action=steps[-1][0],grant_to_entry=int(steps[-1][2])-int(steps[11][2]))
    return result


def direct(mode,p):
    wd=W/("keys10" if mode=="normal" else "retry01")/f"s1-p{p}-c1"
    e=rows(wd/"events")
    assert e[0][0]==907 and e[-1][0]==975 and tuple(publication_sample(e))==(68,68)
    checked={g:t for g,t,op,a,val in rows(wd/"access") if a==0x606c and op==val==1}
    for event,port in zip(e,rows(wd/"oam-port"),strict=True):
        g=event[0]
        assert g==port[0] and event[5]<port[2]<=port[4]<checked[g]<event[6]<event[7]
    old=load(Path("analysis/nes-window1246.json"))["normal"][f"{mode}_{p}"]["ack"]
    pins=load(W/"link-pins.json")[f"{mode}{p}"]["delta"]
    assert len(pins)==108
    return dict(intervals=68,vblank=68,latest_line=max(r[8] for r in e),ack=e[-1][7],
                ack_delta=e[-1][7]-old,driver_delta=[min(pins),max(pins)],sha=digest(wd/"events"))


def shared(p):
    log=(W/f"chain02/game-{p}.log").read_text(errors="replace")
    assert "PASS1223 game CHAIN1225" in log and "Errors: 0," in log and "Fatal:" not in log
    live=[list(map(int,s.split()[2:])) for s in log.splitlines() if s.startswith("# CHAIN1225 ")]
    assert [r[0] for r in live]==list(range(970,976))
    wd=W/f"keys10/s1-p{p}-c1"
    result={}
    for row,e,poll in zip(live,rows(wd/"events")[-6:],rows(wd/"polls.txt")[-6:],strict=True):
        g,_,release,ready,accepted,first,ack=row[:7]
        assert g==e[0]==poll[0] and release<=35102
        assert poll[-2]<ready-305881<=poll[-1]==accepted-305881
        tile=next(int(t.split()[2]) for t in (wd/"dma-events").read_text().splitlines()
                  if t.startswith(f"{g} begin ") and t.split()[4:7]==["4","1","24"])
        assert first-305881==tile-e[2] and ack-305881==e[7]-e[2]
        result[g]=dict(release=release,ready_to_poll=accepted-ready,ack_from_raster=ack)
    return result


def report():
    gate=W/sys.argv[2]
    log=(gate/"vsim.log").read_text(errors="replace")
    assert "PASS1247 banks=2 direct=907 records=20" in log
    assert "Fatal:" not in log and "Errors: 0," in log
    for name in ("nes_resume1247.sv","resume1247_tb.sv"):
        assert digest(gate/name)==digest(Path("tests/nes-functional")/name)
    checks=[list(map(int,(q.split("=")[1] for q in line.split()[2:])))
            for line in log.splitlines() if line.startswith("# READBACK ")]
    assert [r[:2] for r in checks]==[[1,1],[1,2],[1,3],[1,0],[1,0],[2,0]]
    assert all(line.endswith("lag=1") for line in log.splitlines() if line.startswith("# STAGED "))
    live={p:shared(p) for p in (6,24)}
    cpu={f"{mode}_{p}":direct(mode,p) for mode in ("normal","retry") for p in (6,24)}
    return dict(cold=cold(),migration=transitions(),direct=cpu,
        sram_readback_cycles=[r[2] for r in checks if not r[1]],
        live_970_975=live,max_release={p:max(r["release"] for r in live[p].values()) for p in live},
        package_ready=False,scope=[
            "Replay of verified captures 905-907 and modeled SD. The ARM control stays in full mode after the second ACK.",
            "The SRAM checker consumes the recorded ARM E1 map in a separate RTL bench. Final receipt inputs are driven at that boundary.",
            "The 65816 grant is modeled. Its migration time is excluded from the normalized 69-screen direct sample.",
            "Only 970-975 normal mode exercise the concurrent NES core and external SRAM model. Retry is a CPU/driver replay.",
            "No integrated board switchover, cold live release, card latency, IRQ stack bound, new FIT/STA or physical FPS.",
            "Menu exit uses modeled BASE and cartridge after a simulated EXIT selection. No physical SD menu display."
        ])


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
