"""Exercise the final ARM SD paths, including a nonuniform last page."""
import json
import re
from zlib import crc32
from check_surom1085 import Machine, fat16, drive, classify, FOLDER, debug_crc, run
from check_ff12_slot1066 import boot, load
from check_ff3_backdrop1046 import captured, check
from check_tenchi1071 import inspect_plans, colors
from prepare_cart1089 import OUT, PREVIOUS
from test_cart1089 import images, CASES


def slot(mode,raw):
    import struct
    disk=fat16()
    def cold():
        m=boot(OUT,mode,disk,"Fire Emblem.nes")
        m.rom(crc32(raw))
        m.u.mem_write(m.sym["nes_board_id"],bytes([0x8e]))
        m.u.mem_write(m.sym["nes_cart_bytes"],struct.pack("<I",0xc0000))
        m.state=bytearray(2146*8)
        m.battery=bytearray(8192)
        return m
    m=cold()
    data=bytearray((i*17+(i>>8))&255 for i in range(2146*8))
    data[:8]=struct.pack("<II",0,4292)
    data[14]&=252
    m.state[:]=data
    assert m.call("nes_menu_state_io",1,0,live=True)==1 and m.writes
    assert m.call("nes_menu_state_resume")==1
    battery=bytes((i^(i>>8))&255 for i in range(8192))
    m.battery[:]=battery
    assert m.call("nes_menu_state_io",0,0,live=True)==1
    m=cold()
    assert m.call("nes_restore_boot_battery")==1 and m.battery==battery and not m.flags
    m=cold()
    assert load(m,72) and m.early==[0]*72 and m.state==data and not m.flags and not m.writes
    m.rom(crc32(raw)^1)
    assert m.call("nes_menu_state_io",1,1,live=True)==0
    return dict(battery=len(battery),slot=len(data),cold_status_retries=72)


def arm():
    import check_cart_stage1057 as stage
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    results={}
    for mode in ("debug","release"):
        old=Machine(PREVIOUS/mode/"link/src",fat16())
        new=Machine(OUT/mode/"link/src",fat16())
        profiles=set()
        for file in FOLDER.glob("*.nes"):
            raw=file.read_bytes()
            prior=classify(old,raw[:16],len(raw))
            current=classify(new,raw[:16],len(raw))
            if prior:
                profiles.add(prior)
            if crc32(raw) in CASES:
                assert prior==0 and current==0x8e
            else:
                assert prior==current,file.name
        results[mode]={"prior_profiles":sorted(profiles)}
        samples=images()
        samples["v43"]=(FOLDER/"Fire Emblem v43 (K).nes").read_bytes()
        for name,raw in samples.items():
            m=Machine(OUT/mode/"link/src",drive(raw))
            m.u.mem_map(0xe000e000,4096)
            m.u.mem_write(0x0807fc00,b"0:/test.nes\0")
            assert m.call("nes_menu_select_rom",0x0807fc00)==1
            path=bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0].decode()
            assert path==("/sd2snes/nes-m165.bi3" if name=="v43" else "/sd2snes/nes-m165x.bi3")
            if name=="v43":
                results[mode][name]=path
                continue
            for i,b in [(6,4),(7,1),(8,16),(10,1),(11,1)]:
                h=bytearray(raw[:16])
                h[i]^=b
                assert not classify(m,h,len(raw))
            assert not any(classify(m,raw[:16],len(raw)+n) for n in (-1,1))
            result=dict(crc=f"{crc32(raw):08x}",header=raw[:16].hex(),image=path,fill=raw[-1])
            result["state"]=slot(mode,raw)
            if mode=="debug":
                assert debug_crc(raw,OUT,0x8e)==1
                result["verified_pages"]=3072
            else:
                result["launch"]=run(0x8e,OUT,1,raw=raw,image=path,
                                      slot_replies=[bytes.fromhex("8e82000c0000")]*2)
            print(mode,name,"passed",flush=True)
            results[mode][name]=result
        raw=samples["fire010"]
        damaged=raw[:-1]+bytes([raw[-1]^1])
        if mode=="debug":
            assert debug_crc(damaged,OUT,0x8e,rejected_offset=0xbff00)==0
        else:
            run(0x8e,OUT,1,raw=damaged,image="/sd2snes/nes-m165x.bi3",reject_crc=True)
        results[mode]["different_last_byte_rejected"]=True
    (OUT/"arm.json").write_text(json.dumps(results,indent=2)+"\n")


def pixels():
    results={}
    for name,raw in images().items():
        log=OUT/name/"boot-vsim.log"
        text=log.read_text(errors="replace")
        assert "# PASS Fire Emblem" in text
        result={}
        for f,g in captured(log):
            def data(key):
                return bytes.fromhex(re.search(rf"^# {key} {f} ([a-f0-9]+)$",text,re.M)[1])
            source,ram=data("SOURCE"),data("RAM")
            assert len(source)==57344 and len(ram)==4096
            palette={}
            reference=(OUT/f"{name}.ppm").read_bytes().split(b"\n",3)[3]
            assert bytes(palette.setdefault(c,len(palette)) for c in source)==colors(reference)
            pattern=bytearray(raw[0x80010:])
            pattern[0x3b000:0x3c000]=ram
            for lo in range(16,32):
                for hi in range(60):
                    start=(0x3c00+64*(lo-16)+hi)*16
                    pattern[start:start+8]=pattern[4096*lo+0xfd0:4096*lo+0xfd8]
                    pattern[start+8:start+16]=pattern[4096*hi+0xfd8:4096*hi+0xfe0]
            result[f]={"reference_shape_pixels":len(source)}
            for mode in ("debug","release"):
                row=check(OUT/mode/"link/src",[],[(f,g)],board=0x8e,inspect_frame=inspect_plans({f:source},pattern))[f]
                assert row["reconstructed_mismatches"]==0
                result[f][mode]=row
        assert len(result)==2
        results[name]=result
    (OUT/"pixels.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    import sys
    for arg in sys.argv[1:] or ["arm","pixels"]:
        {"arm":arm,"pixels":pixels}[arg]()
