"""Require an in-game capture, reloaded CPU and picture, and matching final links."""
import json,re,struct
from pathlib import Path
from prepare_namco1101 import BOARD,OUT,PRIOR
from probe_namco1099 import ROOT,GAMES
from check_namco1101 import roundtrip
from test_namco1101 import user_slot
from package_nes_kirby1027 import digest,programmer,timing
from package_surom1085 import archives


def incident():
    folder=Path.home()/"Downloads"
    status=dict(s.split("=",1) for s in (folder/"nes-game-last-debug1100.txt").read_text().split())
    assert status.items()>=dict(id="92",crc="390210b2",err="11",rom="0",frames="0",gen="0",stop="1",base="1",rx="42",video="0").items()
    stop=(folder/"nes-stop-debug1100.bin").read_bytes()
    assert len(stop)==328 and stop[20]==11 and stop[324:326]==b"\1\1"
    frames=(folder/"nes-frame-debug1100.bin").read_bytes()
    assert len(frames)==7616 and struct.unpack_from("<III",frames)==(0x31364d44,1100,0) and not any(frames[12:])
    steps=(folder/"nes-progress-debug1100.txt").read_text()
    edges=re.findall(r"stage=(DISPLAY_NEXT|DISPLAY_STOPPED|MENU_PREPARED).*?elapsed_ms=(\d+)",steps)
    assert [k for k,_ in edges]==["DISPLAY_NEXT","DISPLAY_STOPPED"]*2+["MENU_PREPARED"]
    return dict(status=status,edges=edges,restore_ms=int(edges[3][1])-int(edges[2][1]))


def lines(name):
    text=(OUT/(name+".log")).read_text(errors="replace")
    assert "# Errors: 0," in text and "** Fatal" not in text
    return re.findall(r"^# ((?:TRANSIENT|DENIED|REPRO|RESTORED|Youkai restored|SAVE |PASS ).*)$",text,re.M)


def package():
    route=OUT/"fit02"
    for f in BOARD.rglob("*"):
        if not f.is_file():continue
        rel=f.relative_to(BOARD)
        assert f.read_bytes()==(route/"inputs"/rel).read_bytes(),rel
        # These two loader modules are outside the checkpoint bench.
        if str(rel) not in ("nes_rom_boot.sv","nes_rom_spi.sv"):
            assert f.read_bytes()==(OUT/"fit01/inputs"/rel).read_bytes(),rel
    metrics=timing(route)
    traces={k:lines(k) for k in ("old-vsim","cancel-vsim","full-vsim","loader")}
    assert "REPRO checkpoint refused word=2 after address=01e0a4" in traces["old-vsim"]
    assert "PASS STOP during restore, cold boot held" in traces["cancel-vsim"]
    assert sum("retained restart, STOP" in l for l in traces["loader"])==2
    assert sum("PASS damaged CRC" in l for l in traces["loader"])==2
    run=traces["full-vsim"]
    assert "RESTORED user slot" in run and "SAVE gameplay words=1649" in run
    assert "PASS gameplay SAVE cold LOAD 1649 words, 64 CPU fetches and 61440 pixels" in run
    assert not any(l.startswith(("TRANSIENT","DENIED")) for l in run)
    state=(OUT/"gameplay.bin").read_bytes()
    arm=json.loads((OUT/"arm.json").read_bytes())
    for mode,item in arm.items():
        assert item["slot"]==digest(user_slot()[36:]) and item["free"]>0
        assert item["you"]["state"]==item["san"]["state"]==len(state)==13192
    assert arm["release"]["you"]["menu"]["menu_released"]
    image,proof=programmer(route,route,1101)
    metrics["rbf_sha256"]=proof["rbf_sha256"]
    trial=dict(game=GAMES["you"],scene="1100 slot 1a, UP, next visible field, SAVE, cold LOAD, UP",
               continued=True,cold_load=True,saved_bytes=len(state),saved_sha256=digest(state),
               cpu_fetches=64,compared_pixels=61440,firmware={m:a["sha256"] for m,a in arm.items()},
               reloaded={m:roundtrip(m,state) for m in arm},board_sha256=digest(image))
    prior=json.loads((ROOT/"analysis/nes-cart1100.json").read_bytes())
    report=dict(edition=1101,baseline=1100,archives={},board=metrics,arm=arm,traces=traces,
                hardware1100=incident(),gameplay_roundtrips=[trial],
                scope="ROM and SPI checkpoint RTL, separate linked ARM/FatFs and loader tests. No physical 1101 or final SNES pixel claim.")
    archives(report,PRIOR,OUT,prior,{"nes-n163.bi3":image},"nes-cart1101")
    for mode,item in report["archives"].items():
        old=prior["archives"][mode]["files"]
        assert old.keys()==item["files"].keys()
        assert {f for f in old if old[f]!=item["files"][f]}==({"nes-n163.bi3","firmware.stm"} if mode=="debug" else {"nes-n163.bi3"})
        assert not any("restore" in f.lower() or f.lower().endswith((".nes",".nsv",".sav")) for f in old)
    (ROOT/"analysis/nes-cart1101.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":package()
