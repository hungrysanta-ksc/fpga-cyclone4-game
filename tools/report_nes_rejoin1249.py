# SPDX-License-Identifier: MIT
"""Reconcile the new link, two STOP epochs, FatFs and old timing evidence."""
import hashlib,json
from pathlib import Path
from bus_nes_rejoin1249 import P,Y,POLLS,span

def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def report(out):
    link=read(out/"link02/link.json")["candidate"]
    assert link["bytes"]+link["free"]==212992 and link["free"]>=0
    log=(out/"bus01/vsim.log").read_text()
    assert f"REJOIN1249 grants=2 proofs=16384 polls={POLLS} packets=195" in log
    assert "PASS1248 proof=8192 direct=907" in log and "exit=7 crc=1" in log
    assert "Errors: 0" in log and "** Fatal:" not in log
    loop=read(out/"retry.json")
    assert loop["packets"]==195 and loop["d2"]==34 and loop["polls"]==POLLS+7
    assert loop["mail"]==["7a00ff","7a07f801fe"]
    stop=read(out/"stop.json")
    assert [stop[k]["result"] for k in ("old","hold","seen","damaged")]==[5,0,0,5]
    assert len(read(out/"fault.json"))==8
    control=read(out/"link01/fat1000.json")
    tests=[read(out/f"link02/fat{us}.json") for us in (1000,10000)]
    assert control["warning"]==512
    for d in tests:
        assert d["warning"]==0 and d["counts"]==control["counts"]
        assert d["menu"]==loop["menu"] and d["margin"]==loop["margin"]
    irq=read(out/"irq.json")
    assert irq["margin"]>0 and irq["margin"]+irq["extra"]==loop["margin"]
    for n in ("continuation0.json","continuation1.json","link-pins.json"):
        assert sha(out/n)==sha(Y/n)
    assert len(read(out/"continuation0.json"))==69
    ref=read(Path("analysis/nes-window1248.json"))
    phases={}
    for key,v in ref["phases"].items():
        cpu=v["cpu"]
        release=max(t["release"] for t in v["shared"].values())
        assert release<=35102 and cpu["latest_line"]<=246 and cpu["vblank"]==68
        phases[key]=dict(cpu=cpu,shared_970_975_max_release=release)
    return dict(link=link,stop=stop,guards=read(out/"fault.json"),arm=loop,
        rtl=dict(checked_bytes=16384,spi_sha=sha(out/"bus01/wire.txt"),
                 feedback_sha=sha(out/"bus01/feedback.txt"),wait_polls=POLLS,
                 migration_reference_clocks=[span(p) for p in (6,24)]),
        fat_control=control,fat_sector_delay=tests,irq=irq,
        direct_sha=sha(out/"link-pins.json"),inherited_1248=phases,
        scope=["D1 fixtures, CPU bus stimulus and two epochs of the same capture. UART bytes exclude the device.",
               "FatFs on fragmented FAT16 with sector delay ticks only. BASE reconfiguration is assumed.",
               "Handlers measured separately. No physical SD, cartridge pin closure or first menu scanout.",
               "Unchanged RTL/65816. New ARM scroll and pin checks, no new 69-frame CPU or Quartus run."],
        package_ready=False)
if __name__=="__main__":
    r=report(P/"nes-window1249")
    Path("analysis/nes-window1249.json").write_bytes((json.dumps(r,indent=2)+"\n").encode())
    print(r["link"],r["irq"]["margin"])
