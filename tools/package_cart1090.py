"""Require a matching full route, both SRAM directions, cold resume and both ARM links."""
import csv
import json
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1090 import OUT, PRIOR, ROOT


def collect():
    route=OUT/"route"
    board=timing(route)
    inputs={}
    for f in (OUT/"board").rglob("*"):
        if f.suffix not in (".sv",".v",".vhd",".hex",".mif",".qsf",".sdc",".qip"):
            continue
        path=f.relative_to(OUT/"board")
        assert f.read_bytes()==(route/"inputs"/path).read_bytes(),path
        inputs[path.as_posix()]=digest(f.read_bytes())
    board["source_hash"]=digest(json.dumps(inputs,sort_keys=True).encode())
    with (route/"sram.tsv").open() as f:
        rows=list(csv.DictReader(f,delimiter="\t"))
    corners=set(r["corner"] for r in rows)
    assert len(corners)==3
    for corner in corners:
        assert {(r["group"],r["check"]) for r in rows if r["corner"]==corner}=={
            ("input","setup"),("input","hold"),("output","setup"),("output","hold")}
    board["sram_corners"]=sorted(corners)
    tests={}
    for k,file,marker in [
        ("mapper","sx16_pins1090_tb","PASS SX16 4096"),
        ("loader","ff3_load_count_tb","PASS FF3 loader 524288"),
        ("resume","resume-sxrom-vsim","PASS cartridge CPU resume 64 fetches and 6754 words"),
        ("ram","resume-sxrom-vsim","PASS CHR 16384 bytes, battery 32768 bytes")]:
        tests[k]=passed(OUT/(file+".log"),marker)
    links={mode:json.loads((OUT/(mode+".json")).read_bytes()) for mode in ("debug","release")}
    assert links["release"]["launch"]["menu_released"] and links["debug"]["verified_pages"]==2048
    for mode,link in links.items():
        assert link["state"]==dict(battery=32768,slot=54032,cold_status_retries=72)
        assert link["profiles"]==list(range(124,144))
        assert link["firmware_sha256"]==digest((OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes())
    return dict(edition=1090,board=board,tests=tests,arm=links,archives={},physical_pending=True,
                previous_1089_user_confirmed=["Fire Emblem v0.1.0 gameplay","Fire Emblem v1.4 gameplay"])


if __name__=="__main__":
    report=collect()
    prior=json.loads((ROOT/"analysis/nes-cart1089.json").read_bytes())
    image,proof=programmer(OUT/"route",OUT/"route",1090)
    report["board"]["rbf_sha256"]=proof["rbf_sha256"]
    archives(report,PRIOR,OUT,prior,{"nes-sx16.bi3":image},"nes-cart1090")
    (ROOT/"analysis/nes-cart1090.json").write_text(json.dumps(report,indent=2)+"\n")
