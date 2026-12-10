"""Gate the 1088 pair on the old collision, protected SPI restore and linked ARM."""
import argparse
import json
import re
import struct
from pathlib import Path

from unicorn import UC_HOOK_CODE
import check_cart_stage1057 as stage
import check_cart1086 as checks
from check_cart1087 import check as check_files
from check_ff12_slot1066 import load
from package_mixed1068 import digest, passed, programmer, timing
from package_surom1085 import archives
from prepare_cart1088 import CARTS, OUT, PREVIOUS, ROOT


def physical_report():
    folder=Path.home()/"Downloads"
    last=(folder/"nes-game-last-debug1087.txt").read_text().split()
    fields=dict(entry.split("=",1) for entry in last)
    assert fields.items() >= dict(id="7e",crc="7c1cf5fe",start="1",err="11",rom="0",
                                  frames="0",gen="0",stop="1",base="1",rx="42").items()
    stop=(folder/"nes-stop-debug1087.bin").read_bytes()
    assert len(stop)==328 and stop[20:23]==bytes([11,0,0]) and stop[41]==0
    assert stop[324:327]==bytes([1,1,0])
    frame=(folder/"nes-frame-debug1087.bin").read_bytes()
    assert len(frame)==7616 and struct.unpack_from("<III",frame)==(0x31364d44,1087,0)
    assert struct.unpack_from("<H",frame,24)[0]==0
    progress=(folder/"nes-progress-debug1087.txt").read_text()
    events=re.findall(r"stage=(\w+) bytes=\d+ total=\d+ elapsed_ms=(\d+)",progress)
    edges=[(stage,int(ms)) for stage,ms in events if stage in ("DISPLAY_NEXT","DISPLAY_STOPPED")]
    assert [k for k,_ in edges]==["DISPLAY_NEXT","DISPLAY_STOPPED"]*2
    assert events[-1][0]=="MENU_PREPARED"
    return dict(last=fields,display_edges_ms=edges,restart_window_ms=edges[-1][1]-edges[-2][1])


def failed_word(machine,mode,data):
    # Propagate the old endpoint fault on the STATUS following CPU word 1.
    u=machine.u
    hook="checkpoint_exchange"
    u.hook_del(machine.hooks[hook])
    address=machine.sym[hook]&~1

    def deny_next(u,pc,size,name):
        if machine.count==2:
            machine.flags=0x99  # fault, operation, restore direction, held
        machine.hook(u,pc,size,name)

    u.hook_add(UC_HOOK_CODE,deny_next,hook,address,address)
    assert not load(machine,0)
    assert machine.count==2 and not machine.writes and bytes(machine.state[:16])==data[:16]
    if mode=="debug":
        # Trailing fields are generation,u8 result,receiver_error,video_error,
        # inside_transfer,prefetch_left and a byte of 4-byte structure padding.
        from check_ff3_sd1043 import ELFFile
        with (OUT/mode/"link/src/obj-nes-100/sd2snes.elf").open("rb") as f:
            sym=ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name("native_runtime165")[0]
            assert u.mem_read(sym["st_value"]+sym["st_size"]-5,1)[0]==42
    print(mode,"reject partial slot after CPU word 1",flush=True)


def arm():
    prior=json.loads((ROOT/"analysis/nes-cart1086.json").read_bytes())
    stage.OUT=checks.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    for mode in ("debug","release"):
        assert checks.check(mode)==prior["arm"][mode]
    release=OUT/"release/link/src/obj-nes-100/firmware.stm"
    assert digest(release.read_bytes())==prior["archives"]["release"]["files"]["firmware.stm"]
    slots={m:check_files(m,OUT,failed_word) for m in CARTS}
    (OUT/"slots.json").write_text(json.dumps(slots,indent=2)+"\n")


def package():
    prior=json.loads((ROOT/"analysis/nes-cart1087.json").read_bytes())
    slots=json.loads((OUT/"slots.json").read_bytes())
    report=dict(edition=1088,archives={},boards={},slots=slots,release_unchanged=True,previous_run=physical_report(),
                timer_reset_and_sd_selection=True,debug_fault_rx=42,physical=False)
    images={}
    for m,(_,suffix,_,_) in CARTS.items():
        route=OUT/f"verified-{m}"
        result=timing(route)
        project=route/"inputs"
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
        assert changes==["nes_live_joint.sv"]
        result["sources_sha256"]=digest(json.dumps(inputs,sort_keys=True).encode())
        result["changed"]=changes
        result["old"]=passed(OUT/f"bus-{m}-old-vsim.log","REPRO checkpoint refused word=2 after address=")
        assert result["old"].endswith({10:"03c15c",190:"0002d2"}[m])
        result["cancel"]=passed(OUT/f"bus-{m}-cancel-vsim.log","PASS STOP during restore, cold boot held")
        test=OUT/f"bus-{m}-full-vsim.log"
        result["cpu"]=passed(test,"PASS physical slot 2658 SPI words, PSRAM, mapper, 64 CPU reads and visible PPU")
        text=test.read_text(errors="replace")
        assert "TRANSIENT" not in text and "DENIED" not in text
        result["colors"]=int(re.search(r"visible pixels=61440 distinct_colors=(\d+)",text)[1])
        # Use the same ROM path for both pause boundaries. The 1087 fixture
        # drove raw arrays directly and is only a historical observation.
        oracle=OUT/f"bus-{m}-samples-vsim.log"
        passed(oracle,"PASS both pause boundaries match original PRG, CHR and palette")
        samples=re.findall(r"visible pixels=61440 distinct_colors=(\d+)\s+# ORACLE cold=([01]) CPU=(\d+) CHR=(\d+)",
                           oracle.read_text(errors="replace"))
        assert [s[1] for s in samples]==["1","0"]
        result["samples"]={("cold" if c=="1" else "running"):dict(colors=int(colors),cpu=int(cpu),chr=int(chr_reads))
                           for colors,c,cpu,chr_reads in samples}
        assert result["colors"]==result["samples"]["cold"]["colors"]==result["samples"]["running"]["colors"]>1
        assert all(row["cpu"]>=64 and row["chr"]>0 for row in result["samples"].values())
        result["prior_direct_colors"]=prior["boards"][str(m)]["colors"]
        replay=slots[str(m)]
        assert replay["retail"]["commands"]==[96,98,99,100,99,100,99,100]
        assert replay["retail"]["menu_released"] and replay["retail"]["stage_blocks"]==768
        for version,reply,final in ((1086,"0803060000","FAIL_STOP"),(1087,"8200060000","DISPLAY_STOPPED")):
            record=replay[str(version)]
            assert record["status"]==f"{CARTS[m][0]:02x}"+reply
            assert record["debug"][-1]==record["release"][-1]==final
        images[f"nes-{suffix}.bi3"],proof=programmer(route,route,1088)
        result["rbf_sha256"]=proof["rbf_sha256"]
        report["boards"][m]=result
    archives(report,PREVIOUS,OUT,prior,images,"nes-cart1088")
    (ROOT/"analysis/nes-cart1088.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--arm",action="store_true")
    if parser.parse_args().arm:
        arm()
    else:
        package()
