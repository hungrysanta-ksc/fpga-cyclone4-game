"""Add only the writable-pattern MMC5 board and new STM image to each 1097 root."""
import json
from prepare_jump1098 import BOARD,OUT,PRIOR,ROOT
from package_nes_kirby1027 import digest,programmer,timing
from package_surom1085 import archives
from check_nes_shared794 import check
from prepare_cart1092 import renderer

def package():
    route=OUT/"fit03"
    for f in BOARD.rglob("*"):
        if f.is_file():
            assert f.read_bytes()==(route/"inputs"/f.relative_to(BOARD)).read_bytes(),f
    board=timing(route)
    arm=json.loads((OUT/"arm.json").read_bytes())
    assert set(arm)=={"release","debug"}
    for mode,item in arm.items():
        src=OUT/mode/"link/src"
        fw=(src/"obj-nes-100/firmware.stm").read_bytes()
        assert digest(fw)==item["sha256"] and item["free"]>0 and item["state"]==46856
        item["gbc"]=[check(src,renderer(),damage) for damage in (False,True)]
        assert [r["accepted"] for r in item["gbc"]]==[True,False]
    checks={}
    for job in ("jump2","late1800","late3600","loader","slot"):
        log=(OUT/(job+".log")).read_text(errors="replace")
        rows=[s[2:] for s in log.splitlines() if s.startswith(("# PASS ","# RESULT "))]
        assert "# PASS " in log and "# ** Fatal" not in log and "# Errors: 0," in log
        if job not in ("loader","slot"):
            assert "PASS MMC5 IRQ and pins" in log and "PASS state/tile" in log and "patterns=161952" in log
            trace=(OUT/(job+".trace")).read_bytes()
            rows.append(dict(trace_sha256=digest(trace),writes=trace.count(b"\n6 ")))
        checks[job]=rows
    image,proof=programmer(route,route,1098)
    board["rbf_sha256"]=proof["rbf_sha256"]
    prior=json.loads((ROOT/"analysis/nes-cart1097.json").read_bytes())
    report=dict(edition=1098,board=board,arm=arm,checks=checks,archives={},
                scope="Mesen mapper trace replay and synthetic RAM, loader and state tests. Modeled SD and menu. External SRAM electrical margins and live gameplay require hardware.")
    archives(report,PRIOR,OUT,prior,{"nes-ex5r.bi3":image},"nes-cart1098")
    for mode,item in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert item["files"].keys()-old.keys()=={"nes-ex5r.bi3"}
        assert {f for f in old if item["files"][f]!=old[f]}=={"firmware.stm"}
        assert not any("restore" in f.lower() or f.lower().endswith((".nes",".nsv",".sav")) for f in item["files"])
    (ROOT/"analysis/nes-cart1098.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":package()
