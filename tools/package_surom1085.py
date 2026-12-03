"""Gate both SD roots on the routed SUROM image and matching ARM checks."""
import csv
import json
import re
import struct
import zipfile
import zlib
from collections import Counter
from pathlib import Path

import check_cart_stage1057 as stage
from package_mixed1068 import digest, passed, programmer, timing
from prepare_surom1085 import OUT, PREVIOUS, ROOT


def mmc5(name):
    trace = OUT/f"{name}-rtl.log"
    passed(trace, "PASS MMC5 per-register")
    row = next(s for s in trace.read_text(errors="replace").splitlines() if s.startswith("# TRACE "))
    result = {k:int(v) for k,v in re.findall(r"(\w+)=(\d+)", row)}
    assert result["setA"] + result["onlyB"] == 28800 and result["unmatched"] == 0
    high = 0
    latches = Counter()
    enables = 0
    for line in (OUT/f"{name}.trace").read_text().splitlines():
        if not line.startswith("0 "):
            continue
        _,addr,value,_ = (int(s,16) for s in line.split())
        if addr == 0x5130:
            high = value & 3
        elif 0x5120 <= addr <= 0x512b:
            latches[high] += 1
        elif addr == 0x5204 and value & 128:
            enables += 1
    return dict(**result, latched_upper=dict(latches), irq_enables=enables)


def package():
    route = OUT/"fit-epoch"
    board = timing(route)
    project = Path(re.search(r"File: (.+?/ff3-fit-[0-9a-f]+)/", (route/"map.log").read_text())[1])
    board["inputs"] = {}
    for file in (OUT/"board").rglob("*"):
        if file.suffix not in (".v",".sv",".vhd",".hex",".qsf",".mif"):
            continue
        rel = file.relative_to(OUT/"board")
        assert (project/rel).read_bytes() == file.read_bytes(), rel
        board["inputs"][rel.as_posix()] = digest(file.read_bytes())
    with (route/"sram.tsv").open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    corners = {r["corner"] for r in rows}
    assert len(corners)==3
    for corner in corners:
        assert {(r["group"],r["check"]) for r in rows if r["corner"]==corner} == {
            ("input","setup"), ("input","hold"), ("output","setup"), ("output","hold")}
    board["sram_corners"] = sorted(corners)
    tests = {
        "mapper":passed(OUT/"surom1085_tb.log","PASS SUROM"),
        "loader":passed(OUT/"ff3_load_count_tb.log","PASS FF3 loader 524288"),
        "checkpoint":passed(OUT/"resume-1-vsim.log","PASS cartridge CPU resume 64 fetches and 2658 words"),
        "epoch":passed(OUT/"epoch.log","PASS epoch admission"),
    }
    arm = json.loads((OUT/"arm.json").read_bytes())
    assert arm["state"]=={"debug":21264,"release":21264}
    assert arm["validated_pages"]==2048 and arm["launch"]["stage_blocks"]==1024
    assert arm["launch"]["menu_released"] and arm["image"]=="/sd2snes/nes-su.bi3"
    stage.OUT = OUT
    stage.long_run()
    stage.reset_exit()
    tests["release"] = "timer wrap and reset exit"
    ref = json.loads((OUT/"reference.json").read_bytes())
    assert set(ref)==set(arm["headers"])
    report = dict(edition=1085, board=board, arm=arm, tests=tests, reference=ref,
                  mmc5_decoder_only={key:mmc5(key) for key in ("knight2","knight3","danpei2")},
                  archives={})
    image, proof = programmer(route, route, 1085)
    board["rbf_sha256"] = proof["rbf_sha256"]
    prior = json.loads((ROOT/"analysis/nes-fire1084.json").read_bytes())
    archives(report, PREVIOUS, OUT, prior, {"nes-su.bi3":image}, "nes-surom1085")
    (ROOT/"analysis/nes-surom1085.json").write_text(json.dumps(report,indent=2)+"\n")


def archives(report, previous, out, prior, images, document, *, profile_images=None):
    edition = report["edition"]
    if edition >= 1101:
        # A valid pre-existing slot alone does not exercise a new SAVE.
        trials = report.get("gameplay_roundtrips")
        if not trials:
            raise ValueError("missing post-start SAVE / cold LOAD / continued gameplay test")
        for trial in trials:
            if not (trial["game"] and trial["scene"] and trial["saved_bytes"] > 0
                    and trial["continued"] and trial["cold_load"]
                    and trial["compared_pixels"] > 0 and trial["cpu_fetches"] > 0):
                raise ValueError("incomplete gameplay checkpoint test")
            for mode in ("debug", "release"):
                fw = (out/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
                if (trial["firmware"][mode] != digest(fw)
                        or trial["reloaded"][mode] != trial["saved_sha256"]):
                    raise ValueError(f"{mode} firmware or saved state differs from gameplay test")
    assert set(prior["archives"]) == {"debug", "release"}
    for mode, old in prior["archives"].items():
        source = previous/old["zip"]
        assert digest(source.read_bytes()) == old["sha256"]
        with zipfile.ZipFile(source) as z:
            files = {n:z.read("sd2snes/"+n) for n in old["files"]}
        assert {n:digest(v) for n,v in files.items()} == old["files"]
        fw = (out/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        size,crc,inverse = struct.unpack_from("<III",fw,8)
        assert fw[:4]==b"STM3" and len(fw)==size+512<=212992 and zlib.crc32(fw[512:])==crc==(inverse^0xffffffff)
        for kind,ext in (("game-last","txt"),("progress","txt"),("stop","bin"),("frame","bin")):
            assert (f"nes-{kind}-debug{edition}.{ext}".encode() in fw) == (mode=="debug")
        files["firmware.stm"] = fw
        files.update(images)
        if profile_images:
            files.update(profile_images[mode])
        manifest = dict(edition=edition,profile=mode,files={n:digest(v) for n,v in files.items()})
        target = out/f"NES-{edition}-{mode.upper()}-SD-ROOT.zip"
        temp = target.with_suffix(".tmp")
        with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():
                z.writestr("sd2snes/"+n,v)
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
            z.write(ROOT/f"docs/{document}.ko.md","README-KO.txt")
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None
            assert set(z.namelist())=={"sd2snes/"+n for n in files}|{"manifest.json","README-KO.txt"}
            assert {n:digest(z.read("sd2snes/"+n)) for n in files}==manifest["files"]
        temp.replace(target)
        report["archives"][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),flash=len(fw),**manifest)
        print(target.name,len(fw))


if __name__=="__main__":
    package()
