"""Preserve every 1099 FPGA image. Replace only the two checked ARM links."""
import json
from check_nes_shared794 import check
from prepare_cart1092 import renderer
from package_nes_kirby1027 import digest
from package_surom1085 import archives
from probe_namco1099 import ROOT
from test_namco1100 import OUT,PRIOR,GAMES


def package():
    prior=json.loads((ROOT/"analysis/nes-cart1099.json").read_bytes())
    results=json.loads((OUT/"checks.json").read_bytes())
    for mode,item in results["arm"].items():
        src=OUT/mode/"link/src"
        fw=(src/"obj-nes-100/firmware.stm").read_bytes()
        assert digest(fw)==item["sha256"] and item["free"]>0
        for k in GAMES:
            assert item[k]["state"]==13192 and results[k]["old_video_error"]==3
            assert len(results[k]["visible"])>=2 and results[k]["backdrop"]
            assert all(v["reconstructed_mismatches"]==0 for v in results[k][mode].values())
        item["gbc"]=[check(src,renderer(),damage) for damage in (False,True)]
        assert [r["accepted"] for r in item["gbc"]]==[True,False]
    report=dict(edition=1100,baseline=1099,checks=results,archives={},
                scope="Hardware report for san only. Both ROMs run in RTL with direct ROM data. Linked ARM plans against same-field PPU. No physical 1100 or end-to-end SNES playback claim.")
    archives(report,PRIOR,OUT,prior,{},"nes-cart1100")
    for mode,item in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert item["files"].keys()==old.keys() and "nes-n163.bi3" in old
        assert {f for f in old if item["files"][f]!=old[f]}=={"firmware.stm"}
        assert not any("restore" in f.lower() or f.lower().endswith((".nes",".nsv",".sav")) for f in old)
    (ROOT/"analysis/nes-cart1100.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
