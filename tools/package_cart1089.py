"""Package only after both cold boots, tile routing, ARM and fitted board checks."""
import json
import re
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1089 import OUT, PREVIOUS, ROOT, FIRE


def collect():
    board=timing(OUT/"fit")
    inputs={}
    changed=[]
    for file in (OUT/"board").rglob("*"):
        if file.suffix not in (".sv",".v",".vhd",".hex",".mif",".qsf",".sdc",".qip"):
            continue
        rel=file.relative_to(OUT/"board")
        assert file.read_bytes()==(OUT/"fit/inputs"/rel).read_bytes()
        inputs[rel.as_posix()]=digest(file.read_bytes())
        if file.read_bytes()!=(FIRE/"board"/rel).read_bytes():
            changed.append(rel.as_posix())
    board["source_hash"]=digest(json.dumps(inputs,sort_keys=True).encode())
    board["changed"]=sorted(changed)
    report=dict(edition=1089,archives={},board=board,hardware_pending=True,
                previous_1088_user_confirmed=["Gaiden quick load","Magic Kid GooGoo quick load"])
    for name in ("arm","reference","pixels"):
        report[name]=json.loads((OUT/f"{name}.json").read_bytes())
    for name in ("fire010","fire14"):
        assert len(report["pixels"][name])==2
        assert report["arm"]["release"][name]["launch"]["commands"]==[96,98,99,100,99,100,99,100]
        assert report["arm"]["release"][name]["launch"]["menu_released"]
        log=OUT/name/"boot-vsim.log"
        result=passed(log,"PASS Fire Emblem cold boot")
        fields=dict(re.findall(r"(\w+)=(\d+)",passed(log,"ROM prg=")))
        assert int(fields["prg"])>0 and int(fields["chr"])>0
        report.setdefault("boot",{})[name]=dict(result=result,samples=fields)
    for mode in ("debug","release"):
        assert report["arm"][mode]["different_last_byte_rejected"]
    report["tests"]={case:passed(OUT/f"{case}.log",marker) for case,marker in [
        ("map-pins","PASS mapper165 pins"),("map-pending","PASS mapper165 outstanding"),
        ("map-fire010","PASS SH2 60732"),("map-fire14","PASS SH2 60732"),
        ("map-fire010-play","PASS SH2 60732"),("map-fire14-play","PASS SH2 60764"),
        ("planes","PASS 1020 plane"),("normal","PASS cold validation"),
        ("fire_full_length","PASS mapper165 786432-byte")]}
    report["tests"]["spi"]=passed(OUT/"spi/boot-vsim.log","PASS Fire Emblem SPI capture")
    for route in ("fire010","fire14","fire010-play","fire14-play"):
        frames=report["reference"][route]
        total=sum(sum(c.values()) for c in frames.values())
        ram=sum(c.get("ram",0) for c in frames.values())
        assert f"{total} accesses, RAM={ram} " in report["tests"]["map-"+route]
    return report


def package():
    report=collect()
    prior=json.loads((ROOT/"analysis/nes-cart1088.json").read_bytes())
    image,proof=programmer(OUT/"fit",OUT/"fit",1089)
    report["board"]["rbf_sha256"]=proof["rbf_sha256"]
    archives(report,PREVIOUS,OUT,prior,{"nes-m165x.bi3":image},"nes-cart1089")
    (ROOT/"analysis/nes-cart1089.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
