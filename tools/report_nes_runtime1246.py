# SPDX-License-Identifier: MIT
"""Verify the provenance of the normal replay and the separate cold transactions."""
import csv
import json
from pathlib import Path
import sys

from build_nes_runtime1246 import stage
from report_nes_oam1242 import P, area, digest

ROOT=P/"nes-window1246"


def read(path):
    return json.loads((ROOT/path).read_text())


def report():
    a=area(ROOT/"fit02",stage,1245)
    inputs=ROOT/"fit02/inputs"
    prev=P/"nes-window1245/fit01/inputs"
    changes={n.name:digest(n) for n in inputs.iterdir()
             if n.is_file() and digest(n)!=digest(prev/n.name)}
    assert set(changes)=={"board.sdc","nes_live_joint.sv","fxpak_nes_screen137_top.sv"}
    a["changed_inputs"]=changes
    # Neither changed wrapper is in the direct submodule replay. Do not
    # present this as a new whole-top 69-frame run.
    compiled=(P/"nes-window1245/chain03/compile.log").read_text(errors="replace")
    assert not any(k in compiled for k in changes if k.endswith(".sv"))
    prev_result=json.loads(Path("analysis/nes-window1245.json").read_text())
    timing=read("timing.json")
    for k in ("shared","driver"):
        assert timing[k]==prev_result[k]
    assert timing["normal"]["cpu"]==prev_result["cpu"]
    release={p:max(r["release"] for r in by_frame.values())
             for p,by_frame in timing["shared"].items()}
    assert max(release.values())<=35102
    display={}
    for name,run in timing["normal"]["cpu"].items():
        assert run["sample"]==[68,68] and run["latest"]<=246
        display[name]={k:run[k] for k in ("sample","latest","ack")}
    arm=read("link11/link.json")["candidate"]
    image=ROOT/"link11/candidate"
    assert digest(image/"firmware.stm")==arm["sha"]
    assert arm["bytes"]+arm["free"]==212992 and arm["free"]>=0
    arm["elf"]=digest(image/"image.elf")
    bus=ROOT/"bus05"
    log=(bus/"vsim.log").read_text(errors="replace")
    for msg in ("PASS1246 cold=3 deferred=1 direct_control_pending=1",
                "GUARD1246 blocked_stop=1 wrong_generation=1",
                "PASS1244 packets=392 bytes=4768 ack=3 exit=7 crc=1","ROM1245 reads=32768"):
        assert msg in log
    assert "** Fatal:" not in log
    trace=ROOT/"run06"
    for f in ("wire.txt","arrivals.tsv","receipts.bin","expected.txt"):
        assert (ROOT/"run05"/f).read_bytes()==(trace/f).read_bytes()
    assert (bus/"egress.tsv").read_text()==(trace/"arrivals.tsv").read_text()
    assert len((bus/"feedback.txt").read_text().splitlines())==397
    receipts=(trace/"receipts.bin").read_bytes()
    assert len(receipts)==12*392
    assert [i//12+1 for i in range(0,len(receipts),12) if receipts[i]==1]==[132,262,392]
    recover={}
    for phase in (6,24):
        f=ROOT/f"cpu06/stop-{phase}"
        assert (f/"receipts.bin").read_bytes()==receipts
        r=json.loads((f/"result.json").read_text())
        assert r["passed"] and r["commits"]==3 and r["vram_DMA_B"]==22432
        with (f/"window.csv").open() as log:
            events=[v for v in csv.DictReader(log) if v["event"]=="reveal"]
        assert len(events)==3
        frames=[]
        for e,t in zip(events,r["frames"],strict=True):
            assert int(e["g"])==t["generation"] and int(e["line"])<=246
            assert int(e["clock"])<t["ACK_masterclock"]
            frames.append([int(e[k]) for k in ("frame","line","clock")]+[t["ACK_masterclock"]])
        recover[phase]=frames
    trial=read("run06/trial.json")
    loop=read("loop.json")
    assert trial["e1"]==392 and trial["d2"]==loop["blocks"]==51
    assert loop["menu"]==65536 and loop["mail"]==trial["menu_mail"] and loop["frames"]==3
    assert loop["loader"]==["nes_menu_classify076","nes_return_copy_menu"]
    guards=read("fault.json")
    assert set(guards)=={"status","crc","rom","short","abort","ack","sram"}
    return dict(area=a,link=arm,loop=loop,transfer=trial,guards=guards,
        feedback_sha=digest(bus/"feedback.txt"),egress_sha=digest(bus/"egress.tsv"),
        receipts_sha=digest(trace/"receipts.bin"),cold_vram_bytes=22432,
        cold_fields=["VBlank","line","publish_clock","ACK_clock"],cold=recover,
        normal=display,normal_release_max_970_975=release,driver=timing["driver"],
        package_ready=False,
        scope=[
            "1245 direct component traces rechecked, linked ARM driver pins identical. No new 69-frame top-level capture.",
            "Recorded complete D1 input. Checked M4 and FPGA response replay; capture and END strobes driven at the lease interface.",
            "Mesen replay uses 3 CPI and SPI wire charges. No SD media latency, cold release timing or real IRQ stack bound.",
            "EXIT selection injected. load_rom called after assumed BASE restoration with FatFs and cartridge I/O models.",
            "Cold stays full until reset. No re-entry into direct presentation or physical FPS tested."])


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
