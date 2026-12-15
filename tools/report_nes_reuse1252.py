# SPDX-License-Identifier: MIT
"""Cross-check SD access, expiry, recovery, IRQ budget and fixed capture replays."""
import sys,json
from pathlib import Path
from fat_nes_reuse1252 import ROOT,LINK,OLD,ROM
from report_nes_overlap1251 import cold,warm
from schedule_nes_overlap1251 import pressure

def read(name):
    return json.loads((ROOT/name).read_text())

def verify_io():
    fat=read("fat02/fat.json")
    for k in ("fast","ref"):
        arm=fat[k]
        assert arm["receipts"]==198 and not arm["warning"]
        assert arm["mail"]==["7a00ff","7a07f801fe"] and arm["menu_crc32"]=="0xc014b571"
        assert arm["reads"]["0"]["calls"]==778
        logical,physical=read(f"fat02/{k}-io.json")
        def sectors(i):
            return [s for idx,s,n,_ in physical if idx==i]
        s=sectors(100)
        assert len(s)==len(set(s)) and set(s)<=set(sectors(0))
        # Each logical 512B page at 16+N*512 straddles two sectors.
        pages={p for offset,n in logical for p in range(offset//512,(offset+n-1)//512+1)}
        assert {66+2*p for p in pages}=={v for v in s if v>=66}
        if k=="fast":
            start=16+ROM[4]*16384
            assert logical[0]==[0,16] and all(n==512 and offset>=start and (offset-start)%512==0
                                             for offset,n in logical[1:])
            arm["chr_pages"]=[(offset-start)//512 for offset,n in logical[1:]]
            assert len(s)==32
        else:
            assert s==sectors(0)[1:] and len(s)==777
    assert [s["restarted"] for s in fat["stop"]]==[True,True,False]
    assert fat["fast"]["after_stop_insns"]<fat["ref"]["after_stop_insns"]
    return fat

def main(dest):
    assert (ROOT/"link-pins.json").read_bytes()==(OLD/"link-pins.json").read_bytes()
    from test_nes_reuse1252 import jobs
    sent=[tuple(map(int,r.split())) for r in (ROOT/"arm01/host.txt").read_text().splitlines()]
    assert sent==list(jobs("fast"))==list(jobs("ref"))
    assert len(sent)==56
    phases={}
    for lead in (6,24):
        candidate=cold(dest/f"fast-{lead}")
        baseline=cold(dest/f"ref-{lead}",[245,250,245,235] if lead==24 else None)
        assert candidate["first_read_ms"]<baseline["first_read_ms"]
        assert candidate["resume_ms"]<=baseline["resume_ms"]
        for page in (970,972):
            assert (dest/f"fast-{lead}/{page}/receipts.bin").read_bytes()==(ROOT/f"fat02/fast/{page}/receipts.bin").read_bytes()
        direct=warm(lead,ROOT/"final")
        assert direct["last_ack"]==warm(lead,OLD)["last_ack"]
        phases[lead]=dict(pressure=pressure(lead,ROOT),before=baseline,after=candidate,direct=direct)
        print(lead,phases[lead])
    report=dict(scope="Same immutable ROM session only. New begin forces full scan. Separate RTL, FatFs and 65816 runs. No physical SD latency, BASE programming or menu scanout.",
                link=read(f"{LINK}/link.json")["candidate"],irq=read("irq.json"),
                fault=read("fault.json"),expiry=read("negative.json"),fat=verify_io(),
                phases=phases)
    assert all(x["new_packets"]==0 for x in report["expiry"].values())
    for delay in (1000,10000):
        result=read(f"{LINK}/fat{delay}.json")
        assert not result["warning"] and result["menu"]==["nes_menu_classify076","nes_return_copy_menu"]
        report[f"menu_{delay}us"]=result
    Path("analysis/nes-window1252.json").write_bytes((json.dumps(report,indent=2)+"\n").encode())

if __name__=="__main__":main(Path(sys.argv[1]))
