"""Replace only the tested ARM image in each matched 1065 SD package."""
import hashlib
import json
import struct
import zipfile
import zlib
from pathlib import Path
from check_nes_retail_return1054 import run
from prepare_ff12_1066 import ROOT,BASE,OUT

def digest(data):
    return hashlib.sha256(data).hexdigest()

def package():
    prior=json.loads((ROOT/"analysis/nes-mmc1-1065.json").read_text())["archives"]
    slot=json.loads((OUT/"slot.json").read_text())
    sim=(OUT/"resume-sxrom-vsim.log").read_text(errors="replace")
    assert "# READY after 131073 clocks; old PAUSE missed" in sim
    assert "# PASS physical slot 5730 SPI words, 32768 battery bytes and 64 CPU reads" in sim and "# Errors: 0," in sim
    rom=(Path.home()/"Downloads/test/Final Fantasy 1 & 2 (J) [!].nes").read_bytes()
    receipt=run(0x86,OUT,1,raw=rom,image="/sd2snes/nes-sx.bi3",expected_prg_bytes=524288)
    assert receipt["menu_released"] and receipt["stage_blocks"]==1024
    physical=(Path.home()/"Downloads/6f8906ad-80000-1a.nsv").read_bytes()
    assert zlib.crc32(physical[36:])==0x1a29ebfd
    mapper=struct.unpack_from("<Q",physical,36+33*8)[0]
    control,chr0=mapper&31,mapper>>5&31
    assert not control&16 and chr0>>4==1 and ((chr0>>2)&3)==2
    assert int((BASE/"ff2-menu.txt").read_text().splitlines()[-1].split()[1],16)==0x7fffc
    result=dict(supplied_slot=dict(slot=1,mapper_word=hex(mapper),prg_half=1,wram_bank=2),ready_cycles=131073,nes_clock_constraint_ns=45.454,slot=slot,
                restored_spi_words=5730,live_cpu_reads=64,release_loader=receipt,archives={})
    for mode,prev in prior.items():
        assert slot[mode]["restored_bytes"]==45840 and slot[mode]["inactive_legacy_relabeled"]
        old=BASE/prev["zip"]
        assert digest(old.read_bytes())==prev["sha256"]
        with zipfile.ZipFile(old) as z:
            files={name:z.read("sd2snes/"+name) for name in prev["files"]}
        assert {n:digest(v) for n,v in files.items()}==prev["files"]
        fw=(OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        size,crc,inverse=struct.unpack_from("<III",fw,8)
        assert fw[:4]==b"STM3" and len(fw)==512+size<=212992 and zlib.crc32(fw[512:])==crc==(inverse^0xffffffff)
        for kind in ("progress","game-last","frame","stop"):
            assert (f"nes-{kind}-debug1066".encode() in fw)==(mode=="debug")
        files["firmware.stm"]=fw
        manifest=dict(edition=1066,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=OUT/f"NES-1066-{mode.upper()}-SD-ROOT.zip"
        tmp=target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():z.writestr("sd2snes/"+n,v)
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
            z.write(ROOT/"docs/nes-ff12-1066.ko.md","README-KO.txt")
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None and all(digest(z.read("sd2snes/"+n))==v for n,v in manifest["files"].items())
        tmp.replace(target)
        result["archives"][mode]=dict(zip=target.name,bytes=len(fw),sha256=digest(target.read_bytes()),**manifest)
    (ROOT/"analysis/nes-ff12-1066.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":package()
