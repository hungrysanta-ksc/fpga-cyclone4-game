"""Verify final logs and complete SD images before publishing either archive."""
import csv
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path
from package_mixed1068 import passed, read, digest, programmer, timing, decode
from prepare_compat1069 import OUT, PREV
from prepare_ff12_1066 import ROOT
from check_compat1069 import check
from analyze_nes_hardware702 import fault
from decode_nes_game154 import decode as decode_ppu

def physical_stop():
    downloads = Path.home() / "Downloads"
    raw = (downloads / "nes-stop-debug1068.bin").read_bytes()
    summary = dict(word.split("=", 1) for word in (downloads / "nes-game-last-debug1068.txt").read_text().split())
    assert len(raw) == 328 and summary["crc"] == "5bf40aac" and summary["rom"] == "2"
    assert summary["stop"] == summary["base"] == "1" and raw[22] == raw[32] == 1
    high, low = struct.unpack_from("<2I", raw, 12)
    context = fault({"fault_context_hi": f"{high:08x}", "fault_context_lo": f"{low:08x}"})
    high, low = struct.unpack_from("<2I", raw, 24)
    ppu = decode_ppu(high << 32 | low)
    assert (ppu["line"], ppu["dot"], ppu["sprite_fetch"]) == (143, 278, 1)
    assert context["pending_address"] == 0x209fff and context["demand_address"] == 0x2197f7
    return {"generation": int(summary["gen"]), "frames": int(summary["frames"]),
            "ppu": ppu, "context": context, "sha256": digest(raw)}


def package():
    check()
    previous=read(ROOT/"analysis/nes-mixed1068.json")["archives"]
    result={"edition":1069,"physical":False,"arm":read(OUT/"arm.json"),"boards":{},"archives":{}}
    images={}
    for mapper,folder,name in [(1,"fit-bom-final","nes-tb"),(4,"fit-final-4","nes-tf"),
                               (192,"fit-metal-offset","nes-192")]:
        board=OUT/folder
        info=timing(board)
        if mapper==1:
            with (board/"sram.tsv").open() as f:
                rows=list(csv.DictReader(f,delimiter="\t"))
            groups={(r["corner"],r["group"],r["check"]) for r in rows}
            assert len(groups)==12 and len({r["corner"] for r in rows})==3
        if mapper==192:
            for log,marker in [("boundary","PASS stale CHR"),("snapshot","PASS M9K snapshot")]:
                info[log]=passed(OUT/(log+".log"),marker)
            from replay_metal_slot1069 import SLOT
            slot=(Path.home()/"Downloads"/SLOT).read_bytes()
            frames=(OUT/"metal-slot-reference.txt").read_text().splitlines()[:-1]
            control=(OUT/"metal-slot-control.txt").read_text().splitlines()[:-1]
            assert len(frames)==len(control)==60
            first=next(int(a.split()[0]) for a,b in zip(frames,control) if a.split()[2]!=b.split()[2])
            bus=(OUT/"metal-slot-bus.txt").read_text().splitlines()
            assert "MAP 133 143 274 8001 26" in bus and "CHR 133 143 277 1ff7 9ff7 00" in bus
            info["slot_reference"]=dict(payload_bytes=len(slot)-36,sha256=hashlib.sha256(slot).hexdigest(),
                frames=300,first_sample_different_with_a=first,
                physical_stop=physical_stop(),
                frame133=[r for r in bus if r.startswith(("CHR 133 ","MAP 133 "))])
            info["slot_mapper"]=passed(OUT/"slot-mapper.log","PASS mapper=192")
            for route in ("base","candidate"):
                info["edge_"+route]=passed(OUT/f"edge-{route}/resume-192-vsim.log","PASS slot edge")
                assert "demand=2197f7" in info["edge_"+route]
                route_log=OUT/f"slot-{route}/resume-192-vsim.log"
                info["slot_"+route]=passed(route_log,"PASS metal slot")
                hashes=re.findall(r"ROUTE field=(\d+) samples=(\d+) hash=([a-f0-9]+)",route_log.read_text(errors="replace"))
                assert [int(x[0]) for x in hashes]==list(range(10))
                info[route+"_restored_pixels"]=[v[2] for v in hashes]
            assert info["base_restored_pixels"]==info["candidate_restored_pixels"]
            for version in ("base","candidate"):
                path=OUT/f"title-{version}/resume-192-vsim.log"
                if version=="candidate":passed(path,"PASS opening capture")
                lines=re.findall(r"TITLE\s+(\d+) valid=(\d) errors=(\w+) patch=(\w+).*?colors=(\w+) mask=(\w+)",path.read_text(errors="replace"))
                logo=[x for x in lines if 25<=int(x[0])<=30]
                assert len(logo)==6 and all(int(x[4],16).bit_count()>=5 and x[5]=="1c" for x in logo)
                assert all(x[1]==("1" if version=="candidate" else "0") for x in logo)
                info[version+"_logo_fields"]=logo
            assert [r[4] for r in info["base_logo_fields"]]==[r[4] for r in info["candidate_logo_fields"]]
            info["clip"]=passed(OUT/"clip.log","PASS backdrop")
        else:
            info["cart"]=passed(OUT/f"pins-{mapper}.log","PASS mapper=")
            info["loader"]=passed(OUT/f"load-{mapper}.log","PASS FF3 loader")
        image,proof=programmer(board,board,1069)
        assert decode(image)==(board/"board.rbf").read_bytes()
        images[name+".bi3"]=image
        result["boards"][mapper]=dict(**info,programmer=proof)
    for mode,prior in previous.items():
        path=PREV/prior["zip"]
        assert digest(path.read_bytes())==prior["sha256"]
        with zipfile.ZipFile(path) as z:
            files={n:z.read("sd2snes/"+n) for n in prior["files"]}
        assert {n:digest(v) for n,v in files.items()}==prior["files"]
        files.update(images)
        files["firmware.stm"]=(OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        manifest=dict(edition=1069,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=OUT/f"NES-1069-{mode.upper()}-SD-ROOT.zip"
        tmp=target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():z.writestr("sd2snes/"+n,v)
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
            z.write(ROOT/"docs/nes-compat1069.ko.md","README-KO.txt")
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None
            assert {n:digest(z.read("sd2snes/"+n)) for n in files}==manifest["files"]
        tmp.replace(target)
        result["archives"][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),**manifest)
    (ROOT/"analysis/nes-compat1069.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":package()
