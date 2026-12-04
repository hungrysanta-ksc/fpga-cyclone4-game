"""Require the fitted board sources, pin replay, CPU and final ARM checks for both profiles."""
import json
import re
from pathlib import Path
import check_cart_stage1057 as stage
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1086 import OUT, PREVIOUS, ROOT, CARTS
from probe_exrom1086 import OUT as EXROM, GAMES


def counts(path, marker):
    passed(path, marker)
    line = next(s for s in path.read_text(errors="replace").splitlines() if s.startswith("# RESULT "))
    return {k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}


def package():
    arm={mode:json.loads((OUT/f"arm-{mode}.json").read_bytes()) for mode in ("debug","release")}
    assert arm["debug"]["prior_profiles"]==arm["release"]["prior_profiles"]
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    images={}
    report=dict(edition=1086,arm=arm,boards={},mmc5_pins={},archives={},release_timer_and_reset=True)
    for game in GAMES:
        row=counts(EXROM/f"{game}-rtl.log","PASS MMC5 IRQ and pins")
        assert row["errors"]==0 and row["asserted"]>=8
        if game!="jump2":
            assert row["patterns"]==161952 and row["upper"]>0
        if game.startswith("knight"):
            assert row["attributes"]>0
        report["mmc5_pins"][game]=row
    for mapper,(code,suffix,_,crc) in CARTS.items():
        image=f"nes-{suffix}.bi3"
        for mode in arm:
            result=arm[mode]["boards"][str(mapper)]
            assert result["slot"]==21264 and result["profile"]==code and result["crc"]==f"{crc:08x}"
            assert result["image"]=="/sd2snes/"+image
            if mode=="release":
                launch=result["launch"]
                assert launch["stage_blocks"]==768 and launch["sd_writes"]==0
                assert launch["menu_released"] and launch["base"]=="/sd2snes/fpga_base.bi3"
            else:
                assert result["pages"]==1536
        source=OUT/f"board-{mapper}"
        route=OUT/f"fit-{mapper}"
        result=timing(route)
        assert (source/"cart_nrom.sv").read_bytes().endswith((ROOT/"rtl/nes_cart1086.sv").read_text().encode())
        project=Path(re.search(r"File: (.+?/nes-kirby1027-[0-9a-f]+)/",(route/"compile.log").read_text(errors="replace"))[1])
        inputs={}
        for file in source.rglob("*"):
            if file.suffix not in (".v",".sv",".vhd",".hex",".qsf",".mif",".sdc"):continue
            rel=file.relative_to(source)
            assert (project/rel).read_bytes()==file.read_bytes(),rel
            inputs[rel.as_posix()]=digest(file.read_bytes())
        result["sources_sha256"]=digest(json.dumps(inputs,sort_keys=True).encode())
        result["pins"]=counts(OUT/f"{mapper}-rtl.log","PASS cartridge address and slot")
        assert result["pins"]["mapper"]==mapper and result["pins"]["mismatch"]==0
        result["cpu"]=passed(OUT/f"resume-{mapper}-vsim.log","PASS cartridge CPU resume 64 fetches and 2658 words")
        images[image],proof=programmer(route,route,1086)
        result["rbf_sha256"]=proof["rbf_sha256"]
        report["boards"][mapper]=result
    prior=json.loads((ROOT/"analysis/nes-surom1085.json").read_bytes())
    archives(report,PREVIOUS,OUT,prior,images,"nes-cart1086")
    (ROOT/"analysis/nes-cart1086.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
