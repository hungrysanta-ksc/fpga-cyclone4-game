"""Add only the Namco 163 board and new STM image to each 1098 root."""
import json
from itertools import product
from prepare_namco1099 import BOARD,OUT,ROOT
from probe_namco1099 import PRIOR
from package_nes_kirby1027 import digest,programmer,timing
from package_surom1085 import archives
from check_nes_shared794 import check
from prepare_cart1092 import renderer

def identities():
    # At retirement, pending, raw_loaded and raw_run are sampled at the
    # preceding edge. boot_fault remains live, including on a slot STOP.
    bit=(False,True)
    count=0
    for op in range(16):
        for pending,loaded,run,slot,retained,verified,fault in product(bit,repeat=7):
            stop=pending and op==4
            prior=(verified and not (pending and op in (0,1,6)) and
                   (not stop or (slot and run and loaded and not fault)))
            prior=prior or (pending and (op==9 or (op==2 and retained)))
            keep=not pending or (op>1 and op!=6 and (op!=4 or (slot and run and loaded)))
            earn=pending and (op==9 or (op==2 and retained))
            assert prior==((verified and keep and (not stop or not fault)) or earn)
            count+=1
    for phase,freq,carry in product(range(256),range(256),range(2)):
        high=phase+(freq&3)+carry
        limit=256-(freq&252)
        total=phase+freq+carry
        assert (high-limit if high>=limit else high)==(total&255 if total>=256 else high)
    return dict(retention=count,wave_wrap=256*256*2)

def package():
    route=OUT/"fit05"
    for f in BOARD.rglob("*"):
        if f.is_file():
            assert f.read_bytes()==(route/"inputs"/f.relative_to(BOARD)).read_bytes(),f
    board=timing(route)
    arm=json.loads((OUT/"arm.json").read_bytes())
    assert set(arm)=={"release","debug"}
    for mode,item in arm.items():
        src=OUT/mode/"link/src"
        fw=(src/"obj-nes-100/firmware.stm").read_bytes()
        assert digest(fw)==item["sha256"] and item["free"]>0 and all(item[k]["state"]==13192 for k in ("san","you"))
        item["gbc"]=[check(src,renderer(),damage) for damage in (False,True)]
        assert [r["accepted"] for r in item["gbc"]]==[True,False]
    checks={"identities":identities()}
    for job in ("san","you","loader","slot"):
        log=(OUT/(job+".log")).read_text(errors="replace")
        rows=[s[2:] for s in log.splitlines() if s.startswith(("# PASS ","# RESULT "))]
        assert "# PASS " in log and "# ** Fatal" not in log and "# Errors: 0," in log
        if job not in ("loader","slot"):
            assert "PASS N163 writes=" in log
            trace=(OUT/(job+".trace")).read_bytes()
            writes=sum(line.startswith(b"0 ") for line in trace.splitlines())
            assert f"PASS N163 writes={writes} " in log
            rows.append(dict(trace_sha256=digest(trace),writes=writes))
        elif job=="loader":
            assert len(rows)==2 and all("retained restart, STOP" in r for r in rows)
        else:
            assert "PASS slot 1649 words 12672 RAM bytes" in log
        checks[job]=rows
    image,proof=programmer(route,route,1099)
    board["rbf_sha256"]=proof["rbf_sha256"]
    prior=json.loads((ROOT/"analysis/nes-cart1098.json").read_bytes())
    report=dict(edition=1099,board=board,arm=arm,checks=checks,archives={},
                scope="Mesen mapper trace replay and synthetic RAM, loader and state tests. Modeled SD and menu. Audio fidelity and live gameplay require hardware.")
    archives(report,PRIOR,OUT,prior,{"nes-n163.bi3":image},"nes-cart1099")
    for mode,item in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert item["files"].keys()-old.keys()=={"nes-n163.bi3"}
        assert {f for f in old if item["files"][f]!=old[f]}=={"firmware.stm"}
        assert not any("restore" in f.lower() or f.lower().endswith((".nes",".nsv",".sav")) for f in item["files"])
    (ROOT/"analysis/nes-cart1099.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":package()
