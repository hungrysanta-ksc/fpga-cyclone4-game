"""Verify the exact wide board, preserve all installed 1092 profiles, build both archives."""
import json, re
from prepare_exrom1096 import BOARD,OUT,ROOT
from prepare_exrom1094 import GAMES
from package_nes_kirby1027 import digest,programmer,timing
from package_surom1085 import archives
from check_nes_shared794 import check
from prepare_cart1092 import renderer

def package():
    route=OUT/"fit04"
    for f in BOARD.rglob("*"):
        if f.is_file():
            assert f.read_bytes()==(route/"inputs"/f.relative_to(BOARD)).read_bytes(),f
    board=timing(route)
    arm=json.loads((OUT/"arm.json").read_bytes())
    resume=json.loads((OUT/"resume.json").read_bytes())
    assert set(resume)==set(GAMES)|{"voyage"}
    for item in resume.values():
        assert item["commands"]==[96,98]+[99,100]*3 and item["menu_released"]
    for mode,item in arm.items():
        fw=(OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        assert digest(fw)==item["sha256"] and item["free"]>0
        item["gbc"]=[check(OUT/mode/"link/src",renderer(),damage) for damage in (False,True)]
        assert [r["accepted"] for r in item["gbc"]]==[True,False]
        assert all(item[name]["state"]==22280 and item[name]["d0_sram"]==21 for name in GAMES)
    records={}
    for game in GAMES:
        log=(OUT/f"hold-{game}.log").read_text(errors="replace")
        assert "# PASS CPU IRQ" in log and "# CAPTURE errors=0000000" in log
        assert "# CPU status=c0" in log and "# CART status=c0" in log
        spi=(OUT/f"{game}-spi.log").read_text(errors="replace")
        records[game]=[s for s in (log+"\n"+spi).splitlines() if re.match(r"^# (IRQ line|CART status|CPU status|CAPTURE errors|PASS CPU|PASS SPI165)",s)]
        assert len(records[game])==6
    assert (OUT/"loader.log").read_text(errors="replace").count("# PASS ExROM")==2
    image,proof=programmer(route,route,1096)
    board["rbf_sha256"]=proof["rbf_sha256"]
    prior=json.loads((ROOT/"analysis/nes-cart1092.json").read_bytes())
    report=dict(edition=1096,board=board,arm=arm,resume=resume,controlled_irq=records,
                scope="Loader boundary tests and CPU IRQ capture use simulated memories. SD and checkpoint peripherals are modeled. Physical play and graphics not verified.",archives={})
    archives(report,OUT.parent/"nes-cart1092",OUT,prior,{"nes-ex5w.bi3":image},"nes-cart1096")
    for mode,item in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert item["files"].keys()==old.keys()|{"nes-ex5w.bi3"}
        assert {f for f in old if item["files"][f]!=old[f]}=={"firmware.stm"}
        assert not any("restore" in f.lower() or f.lower().endswith((".nes",".nsv",".sav")) for f in item["files"])
    (ROOT/"analysis/nes-cart1096.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":package()
