"""Match physical fault words, compare sampled bytes, bind both full fits and ARM links."""
import csv
import json
import re
import struct
from analyze_nes_hardware702 import fault
from decode_nes_game154 import decode
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1091 import OUT, PRIOR, ROOT
from test_cart1091 import D


def evidence(name,version):
    data=(D/f"nes-stop-debug{version}.bin").read_bytes()
    hi,lo=struct.unpack_from("<II",data,12)
    context=fault(dict(fault_context_hi=f"{hi:08x}",fault_context_lo=f"{lo:08x}"))
    hi,lo=struct.unpack_from("<II",data,24)
    ppu=decode(hi<<32|lo)
    assert context["pending_address"]==context["demand_address"] and not context["rom_response"]
    assert (ppu["line"],ppu["dot"])==((90,265) if name=="ff2" else (12,318))
    rows=[]
    for fixed in (0,1):
        for phase in (1,2):
            path=OUT/f"{name}-{fixed}-vsim{phase}.log"
            passed(path,"PASS deadline replay")
            fields=dict(re.findall(r"(\w+)=\s*([0-9a-fx]+)",passed(path,"EDGE ")))
            raw=fields.pop("context")
            row={k:int(v) for k,v in fields.items()}
            assert row["fix"]==fixed and row["cpu"]==int(name=="ff2")
            if fixed:
                assert row["fault"]==0 and row["stalls"]==3 and row["sample"]>=row["arrival"]
            else:
                assert raw==context["raw"] and row["grant"]<row["sample"]<row["arrival"]
            rows.append(dict(phase=phase,**row))
    return dict(edition=version,context=context,ppu=ppu,read_boundary_replay=rows)


def board(name,route):
    result=timing(route)
    inputs={}
    for f in (OUT/name).rglob("*"):
        if f.suffix not in (".sv",".v",".vhd",".hex",".mif",".qsf",".sdc",".qip"):
            continue
        path=f.relative_to(OUT/name)
        assert f.read_bytes()==(route/"inputs"/path).read_bytes(),path
        inputs[path.as_posix()]=digest(f.read_bytes())
    result["source_hash"]=digest(json.dumps(inputs,sort_keys=True).encode())
    if name=="ff2":
        with (route/"sram.tsv").open() as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        corners=set(r["corner"] for r in rows)
        assert len(corners)==3
        for corner in corners:
            assert {(r["group"],r["check"]) for r in rows if r["corner"]==corner}=={
                ("input","setup"),("input","hold"),("output","setup"),("output","hold")}
        result["sram_corners"]=sorted(corners)
    return result


def package():
    prior=json.loads((ROOT/"analysis/nes-cart1090.json").read_bytes())
    older=json.loads((ROOT/"analysis/nes-cart1089.json").read_bytes())
    links={mode:json.loads((OUT/(mode+".json")).read_bytes()) for mode in ("debug","release")}
    for mode,link in links.items():
        assert prior["archives"][mode]["files"]["nes-tf.bi3"]==older["archives"][mode]["files"]["nes-tf.bi3"]
        assert link["state"]==dict(battery=32768,slot=54032,cold_status_retries=72)
        assert link["profiles"]==list(range(124,144))
        assert link["firmware_sha256"]==digest((OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes())
    assert links["release"]["firmware_sha256"]==prior["archives"]["release"]["files"]["firmware.stm"]
    assert links["debug"]["verified_pages"]==2048 and links["debug"]["mickey"]["verified_pages"]==1024
    for key,blocks in (("launch",1024),("mickey",512)):
        launch=links["release"][key]
        assert launch["menu_released"] and launch["stage_blocks"]==blocks and not launch["sd_writes"]
    report=dict(edition=1091,arm=links,boards={},archives={},physical_pending=True)
    path=OUT/"resume-sxrom-vsim.log"
    report["resume"]=[passed(path,marker) for marker in ("PASS cartridge CPU resume 64 fetches and 6754 words",
                                                        "PASS CHR 16384 bytes, battery 32768 bytes")]
    images={}
    for name,folder,file,version in [("ff2","fit-ff2","nes-sx16.bi3",1090),
                                     ("mickey","route-mickey","nes-tf.bi3",1089)]:
        route=OUT/folder
        tests=evidence(name,version)
        result=board(name,route)
        images[file],proof=programmer(route,route,1091)
        report["boards"][name]=dict(**result,rbf_sha256=proof["rbf_sha256"],tests=tests)
    archives(report,PRIOR,OUT,prior,images,"nes-cart1091")
    (ROOT/"analysis/nes-cart1091.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
