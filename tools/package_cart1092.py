"""Gate the installed core menus, FF2 physical read edges and full routes."""
from pathlib import Path
import csv
import json
import re
import struct
import zipfile
from zlib import crc32
from prepare_cart1092 import OUT,ROOT,PRIOR,SOURCES,OLD,NEW,renderer
from package_mixed1068 import digest,passed,programmer,timing
from package_surom1085 import archives
from package_nes_kirby1027 import decode
from analyze_nes_hardware702 import fault
from decode_nes_game154 import decode as decode_ppu

# Physical image receipts for the input of each build. The four play-only
# clients have no overlay in their 5120-byte ROM and retain their exact bits.
PREVIOUS={
 "m10":"nes-cart1088/verified-10","m190":"nes-cart1088/verified-190",
 "m165x":"nes-cart1089/fit","sx16":"nes-cart1091/fit-ff2",
 "m7":"nes-carts1059/fit-7","192":"nes-compat1070/fit-192",
 "tb":"nes-compat1070/fit-tetris-final","sx":"nes-compat1071/fit-sx-rows",
 "m5":"nes-dq4-movement1061/fit","ex5":"nes-exrom1077/fit-end",
 "chrram":"nes-ff3-movement1052/fit-c","m21":"nes-fire1081/fit-21-final2",
 "m165":"nes-fire1084/fit-pattern","191":"nes-mixed1068/fit-fields-191",
 "m1":"nes-mmc1-1065/fit-zelda1","su":"nes-surom1085/fit-epoch",
 "vrc6":"nes-vrc61080/fit","retail-m5":"nes-carts1059/fit-5",
 "retail-chrram":"nes-pair1054/fit-ram-retail"}
PLAY_ONLY={"tf":"nes-cart1091/mickey","m3":"nes-carts1056/board-3",
           "chrrom":"nes-kirby1035/board-times","m4-32":"nes-compat1071/board"}


def board(name,old,route):
    original=OUT.parent/SOURCES[name]
    prior=OUT.parent/PREVIOUS[name]
    assert decode(old)==(prior/"board.rbf").read_bytes()
    base=bytes.fromhex((original/"sink-program.hex").read_text())
    current=bytes.fromhex((route/"inputs/sink-program.hex").read_text())
    assert base.count(OLD)==1 and current==base.replace(OLD,NEW)
    inputs={}
    changed=[]
    for f in (OUT/name).rglob("*"):
        if f.suffix not in (".sv",".v",".vhd",".hex",".mif",".qsf",".sdc",".qip"):
            continue
        path=f.relative_to(OUT/name)
        assert f.read_bytes()==(route/"inputs"/path).read_bytes(),path
        if f.read_bytes()!=(original/path).read_bytes():
            changed.append(path.as_posix())
        inputs[path.as_posix()]=digest(f.read_bytes())
    if name=="sx16":
        assert set(changed)=={"sink-program.hex","rtl/nes.v","nes_menu_reply.sv",
                             "nes_screen_status151.sv","nes_display1010.sv"}
    else:
        assert changed==["sink-program.hex"]
    value=timing(route)
    if (prior/"sram.tsv").exists():
        with (route/"sram.tsv").open() as file:
            rows=list(csv.DictReader(file,delimiter="\t"))
        corners=set(r["corner"] for r in rows)
        assert len(corners)==3
        for c in corners:
            assert {(r["group"],r["check"]) for r in rows if r["corner"]==c}=={
                ("input","setup"),("input","hold"),("output","setup"),("output","hold")}
        value["sram_corners"]=len(corners)
    value.update(changed=sorted(changed),source_hash=digest(json.dumps(inputs,sort_keys=True).encode()),
                 program=digest(current))
    return value


def tests():
    hi,lo=struct.unpack_from("<II",(Path.home()/"Downloads/nes-stop-debug1091.bin").read_bytes(),12)
    ctx=fault(dict(fault_context_hi=f"{hi:08x}",fault_context_lo=f"{lo:08x}"))
    assert ctx["raw"]=="140287fcd207fe69" and ctx["demand_address"]^ctx["pending_address"]==0x40000
    hi,lo=struct.unpack_from("<II",(Path.home()/"Downloads/nes-stop-debug1091.bin").read_bytes(),24)
    ppu=decode_ppu(hi<<32|lo)
    assert (ppu["line"],ppu["dot"])==(68,1)
    counts=[]
    for phase in (1,2):
        passed(OUT/f"ff2-1-vsim{phase}.log","PASS deadline replay")
        for fixed in (0,1):
            log=OUT/f"bank{fixed}-1-vsim{phase}.log"
            passed(log,"PASS deadline replay FF2 bank switch")
            text=log.read_text(errors="replace")
            rows=[dict(re.findall(r"(\w+)=\s*([0-9a-f]+)",s)) for s in text.splitlines() if "# BANK fixed=" in s]
            assert len(rows)==8+fixed
            assert {(int(r["div"]),int(r["phase"])) for r in rows}=={(i,j) for i in (11,12) for j in range(1,5)}
            failed=sum(r["context"]==ctx["raw"] for r in rows)
            if fixed:
                assert not failed and all(r["code"]=="0" and r["issue"]==r["cpu"]=="1"
                                          and r["holds"]=="5" for r in rows)
                passed(log,"PASS different bytes")
            else:
                assert failed==5
            counts.append(dict(phase=phase,guarded=bool(fixed),original_cases=8,matched_fault=failed,
                               stalls=[int(r["holds"]) for r in rows[:8]]))
    for profile in ("tb","sx16"):
        for mode in ("resume","load","exit","turbo"):
            assert "PASS " in (OUT/f"menu-{profile}-{mode}.log").read_text(errors="replace")
    assert "PASS GBC both paths 48" in (OUT/"menu-gbc.log").read_text(errors="replace")
    replay=json.loads((OUT/"gbc-replay.json").read_bytes())
    assert set(replay)==set("78 87 97 107 125 154 169".split())
    for frame,r in replay.items():
        assert r["active"]==1 and (r["menu"]==23040)==(frame=="125")
        assert (r["matches"]==23040)==(frame!="125")
    return dict(physical_fault=ctx,ppu=ppu,bank_replay=counts,menu_65816_cases=8,gbc_input_cases=48,
                gbc_galaga=replay,
                menu=passed(OUT/"menu-vsim.log","PASS FF3 menu"),
                checkpoint=passed(OUT/"resume-sxrom-vsim.log","PASS cartridge CPU resume 64 fetches and 6754 words"),
                ram=passed(OUT/"resume-sxrom-vsim.log","PASS CHR 16384 bytes, battery 32768 bytes"))


def package():
    prior=json.loads((ROOT/"analysis/nes-cart1091.json").read_bytes())
    links={mode:json.loads((OUT/(mode+".json")).read_bytes()) for mode in ("debug","release")}
    images={"gbc_snes.bin":(OUT/"renderer/gbc_snes.bin").read_bytes()}
    assert images["gbc_snes.bin"]==renderer()
    for mode,link in links.items():
        assert link["firmware_sha256"]==digest((OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes())
        assert link["profiles"]==list(range(124,144))
        assert link["state"]==dict(battery=32768,slot=54032,cold_status_retries=72)
        assert [r["accepted"] for r in link["gbc"]]==[True,False]
        assert all(r["required_crc"]==f"{crc32(renderer()):08x}" for r in link["gbc"])
    assert links["debug"]["verified_pages"]==2048 and links["debug"]["mickey"]["verified_pages"]==1024
    for k in ("launch","mickey"):
        assert links["release"][k]["menu_released"] and not links["release"][k]["sd_writes"]
    report=dict(edition=1092,physical_pending=True,mickey1091_gameplay=True,tests=tests(),boards={},arm=links,archives={})
    variants={"debug":{},"release":{}}
    names={k.removeprefix("retail-") for k in SOURCES}
    with zipfile.ZipFile(PRIOR/prior["archives"]["debug"]["zip"]) as z, \
         zipfile.ZipFile(PRIOR/prior["archives"]["release"]["zip"]) as retail:
        assert {n[12:-4] for n in z.namelist() if n.startswith("sd2snes/nes-")}==names|set(PLAY_ONLY)
        assert decode(retail.read("sd2snes/nes-chrrom.bi3"))==(OUT.parent/"nes-pair1054/fit-rom-retail/board.rbf").read_bytes()
        for name,src in PLAY_ONLY.items():
            b=bytes.fromhex((OUT.parent/src/"sink-program.hex").read_text())
            assert len(b)==5120 and OLD not in b
        report["unchanged_without_overlay"]=sorted(PLAY_ONLY)
        for name in SOURCES:
            base=name.removeprefix("retail-")
            file=f"nes-{base}.bi3"
            mode="debug" if name==base else "release"
            dest=variants[mode] if "retail-"+base in SOURCES else images
            route=OUT/("shared-sx16" if name=="sx16" else "route-"+name)
            value=board(name,(z if name==base else retail).read("sd2snes/"+file),route)
            dest[file],proof=programmer(route,route,1092)
            value["rbf_sha256"]=proof["rbf_sha256"]
            report["boards"][name]=value
            print(name,value["min_slack_ns"],flush=True)
    assert variants["debug"].keys()==variants["release"].keys()=={"nes-chrram.bi3","nes-m5.bi3"}
    archives(report,PRIOR,OUT,prior,images,"nes-cart1092",profile_images=variants)
    debug,release=(report["archives"][k]["files"] for k in ("debug","release"))
    assert debug.keys()==release.keys()
    assert {n for n in debug if debug[n]!=release[n]}=={"firmware.stm","nes-chrrom.bi3",*variants["debug"]}
    for mode,arc in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert old.keys()==arc["files"].keys()
        assert {n for n in old if old[n]!=arc["files"][n]}==set(images)|set(variants[mode])|{"firmware.stm"}
        assert not any("restore" in n.lower() or n.lower().endswith((".nes",".nsv",".sav")) for n in old)
    (ROOT/"analysis/nes-cart1092.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    package()
