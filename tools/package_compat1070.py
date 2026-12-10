"""Package only matched, routed images and tested Cortex-M4 links."""
import csv
import json
import re
from pathlib import Path
import zipfile
from package_mixed1068 import passed, read, digest, programmer, timing, decode
from prepare_compat1070 import OUT, PREVIOUS
from prepare_ff12_1066 import ROOT


def route_hashes(path):
    return re.findall(r"ROUTE field=(\d+) samples=\d+ hash=([0-9a-f]+)",path.read_text(errors="replace"))


def planner_windows():
    from check_ff3_backdrop1046 import captured, check
    # A captured mixed normal/raw field exercises the independently generated
    # HDMA enable table in addition to the direct (no raw rows) display path.
    _, geometry=next(captured(OUT.parent/"nes-mmc1-1065/title-fix/resume-1-vsim.log"))
    for mode in ("debug","release"):
        for mask,window in ((24,17),(26,16),(28,1),(30,0)):
            fields=list(geometry)
            fields[2]=[(v&~(255<<36)) | mask<<36 if v>>36&255==30 else v for v in fields[2]]
            check(OUT/mode/"link/src",[],[(1,fields)],board=0x8a,expected_window=(mask,window))


def package():
    from check_compat1069 import check
    from check_nes_retail_return1054 import run
    from probe_mixed1067 import CASES
    planner_windows()
    check(OUT,1070)
    arm=read(OUT/"arm.json")
    metal=(Path.home()/"Downloads/test"/CASES[192][0]).read_bytes()
    arm["release"]["metal_launch"]=run(0x88,OUT,1,raw=metal,image="/sd2snes/nes-192.bi3",expected_prg_bytes=524288)
    result=dict(edition=1070,arm=arm,boards={},archives={})
    reference=read(OUT/"field-report.json")
    context=next(item["fault"] for item in reference["hardware"].values() if item["summary"]["crc"]=="5bf40aac")
    assert context["raw"]=="44018fa7a807d3d4"
    assert "CPU 168 143 273 d3d4 60" in (OUT/"metal-slot-bus.txt").read_text().splitlines()
    result["previous_physical"]={item["summary"]["crc"]:item["summary"] for item in reference["hardware"].values()}
    result["previous_cpu_fault"]=context
    images={}
    for number,name,folder in ((1,"nes-tb.bi3","fit-tetris-final"),(192,"nes-192.bi3","fit-192")):
        fit=OUT/folder
        checks=timing(fit)
        if number==1:
            with (fit/"sram.tsv").open() as f:
                groups={(r["corner"],r["group"],r["check"]) for r in csv.DictReader(f,delimiter="\t")}
            assert len(groups)==12
            checks["title"]=passed(OUT/"opening/resume-1-vsim.log","PASS opening captured")
            rows=[[int(s,16) for s in line.split()] for line in (OUT/"window/pixels.txt").read_text().splitlines()]
            for mask,row in zip((24,26,28,30),rows,strict=True):
                assert row==[0xff00 if 4<=x<12 and (x>=8 or mask&4) else 0xff0000 if x>=8 or mask&2 else 0 for x in range(16)]
            checks["window_pixels"]=64
            checks["raster"]=passed(OUT/"left_masks1070_tb.log","PASS all four")
            events=[s.split() for s in (OUT/"stage-mask.trace").read_text().splitlines()]
            for f in (150,750,1050,1500):
                writes=[r for r in events if int(r[0]) in (f-1,f)]
                assert writes and all(int(r[1])>=240 and int(r[3],16)==0x1a for r in writes)
            checks["nes_reference_fields"]=[150,750,1050,1500]
        else:
            for version in ("base","candidate"):
                log=OUT/("cpu-"+version)/"resume-192-vsim.log"
                passed(log,"PASS slot edge cpu")
                checks[version]=next(s[2:] for s in log.read_text(errors="replace").splitlines() if s.startswith("# TIMES"))
            checks["negative_cpu"]=passed(OUT/"cpu-candidate/resume-192-vsim.log","PASS CPU abort")
            checks["restored_slot"]=passed(OUT/"slot-candidate/resume-192-vsim.log","PASS metal slot")
            current=route_hashes(OUT/"slot-candidate/resume-192-vsim.log")
            assert len(current)==10 and current==route_hashes(PREVIOUS/"slot-candidate/resume-192-vsim.log")
            checks["slot_fields"]=len(current)
            assert "code=1" in checks["base"] and "code=0" in checks["candidate"]
        image,receipt=programmer(fit,fit,1070)
        assert decode(image)==(fit/"board.rbf").read_bytes()
        images[name]=image
        result["boards"][number]=dict(**checks,programmer=receipt)
    for mode,old in read(ROOT/"analysis/nes-compat1069.json")["archives"].items():
        path=PREVIOUS/old["zip"]
        assert digest(path.read_bytes())==old["sha256"]
        with zipfile.ZipFile(path) as z:
            files={name:z.read("sd2snes/"+name) for name in old["files"]}
        assert {n:digest(v) for n,v in files.items()}==old["files"]
        files.update(images)
        files["firmware.stm"]=(OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        assert len(files["firmware.stm"])==arm[mode]["flash"]<=212992
        manifest=dict(edition=1070,profile=mode,files={n:digest(v) for n,v in files.items()})
        dest=OUT/f"NES-1070-{mode.upper()}-SD-ROOT.zip"
        tmp=dest.with_suffix(".tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():z.writestr("sd2snes/"+n,v)
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
            z.write(ROOT/"docs/nes-compat1070.ko.md","README-KO.txt")
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None and all(digest(z.read("sd2snes/"+n))==h for n,h in manifest["files"].items())
        tmp.replace(dest)
        result["archives"][mode]=dict(zip=dest.name,sha256=digest(dest.read_bytes()),**manifest)
    (ROOT/"analysis/nes-compat1070.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":package()
