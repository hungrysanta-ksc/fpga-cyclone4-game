"""Gate both 1087 archives on the actual slot STOP and supplied checkpoint replays."""
import json
import re
from pathlib import Path
import check_cart_stage1057 as stage
import check_cart1086 as checks
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1087 import OUT, PREVIOUS, ROOT, CARTS


def package():
    prior=json.loads((ROOT/"analysis/nes-cart1086.json").read_bytes())
    slots=json.loads((OUT/"slots.json").read_bytes())
    stage.OUT=checks.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    for mode in ("debug","release"):
        assert checks.check(mode)==prior["arm"][mode]
    release=OUT/"release/link/src/obj-nes-100/firmware.stm"
    assert digest(release.read_bytes())==prior["archives"]["release"]["files"]["firmware.stm"]
    report=dict(edition=1087,archives={},boards={},slots=slots,release_unchanged=True,
                timer_reset_and_sd_selection=True)
    images={}
    for m,(code,suffix,_,_) in CARTS.items():
        route=OUT/f"fit-{m}"
        result=timing(route)
        project=Path(re.search(r"File: (.+?/nes-kirby1027-[0-9a-f]+)/",(route/"compile.log").read_text(errors="replace"))[1])
        src=OUT/f"board-{m}"
        inputs={}
        changes=[]
        for file in src.rglob("*"):
            if file.suffix not in (".v",".sv",".vhd",".hex",".qsf",".mif",".sdc"):continue
            rel=file.relative_to(src)
            assert (project/rel).read_bytes()==file.read_bytes(),rel
            if (PREVIOUS/src.name/rel).read_bytes()!=file.read_bytes():
                changes.append(rel.as_posix())
            inputs[rel.as_posix()]=digest(file.read_bytes())
        assert changes==["nes_rom_spi.sv"]
        result["sources_sha256"]=digest(json.dumps(inputs,sort_keys=True).encode())
        result["changed"]=changes
        result["count"]=passed(OUT/f"cart1087_{m}-pins.log",f"PASS {code:x} integrated byte count")
        result["negative"]=passed(OUT/f"cart1087_{m}-normal.log","PASS cold validation")
        test=OUT/f"resume-{m}-vsim.log"
        result["cpu"]=passed(test,"PASS physical slot 2658 words, mapper, 64 CPU reads and visible PPU")
        result["colors"]=int(re.search(r"visible pixels=61440 distinct_colors=(\d+)",test.read_text(errors="replace"))[1])
        assert result["colors"]>1
        replay=slots[str(m)]
        assert replay["retail"]["commands"]==[96,98,99,100,99,100,99,100]
        assert replay["retail"]["menu_released"] and replay["retail"]["stage_blocks"]==768
        for version,reply,final in ((1086,"0803060000","FAIL_STOP"),(1087,"8200060000","DISPLAY_STOPPED")):
            record=replay[str(version)]
            assert record["status"]==f"{code:02x}"+reply
            assert record["debug"][-1]==record["release"][-1]==final
        images[f"nes-{suffix}.bi3"],proof=programmer(route,route,1087)
        result["rbf_sha256"]=proof["rbf_sha256"]
        report["boards"][m]=result
    archives(report,PREVIOUS,OUT,prior,images,"nes-cart1087")
    (ROOT/"analysis/nes-cart1087.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
