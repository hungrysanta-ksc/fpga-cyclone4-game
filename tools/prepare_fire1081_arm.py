"""Generate and verify both linked Fire Emblem mapper 165 ARM profiles."""
import hashlib
import json
import shutil
import struct
import sys
import zlib
from pathlib import Path

from check_cart_state1059 import state
from check_ff3_sd1043 import Machine
from check_nes_pair1054 import drive
from check_nes_retail_return1054 import run
from package_exrom1072 import debug_crc
from package_mixed1068 import digest
from prepare_nes_kirby1023 import edit
from quickload_fix1080 import OUT as PRIOR

OUT = PRIOR.with_name("nes-fire1081")
ROM = Path.home() / "Downloads/test/Fire Emblem v43 (K).nes"
PROFILE = 0x8e
FF3_NES2 = ROM.parent / "Final Fantasy III (Japan).nes"


def prepare(mode):
    dst = OUT / mode / "link"
    shutil.copytree(PRIOR / mode / "link", dst, dirs_exist_ok=True)
    src = dst / "src"
    # MMC3-compatible PRG with a shared 4 KiB CHR RAM page selected by
    # two independent PPU latches. Legacy iNES cannot spell the CHR RAM size.
    edit(src, "nes_cartridge_header.h",
         ("   if(c->mapper==5 && c->prg_size==1048576) return 0x84;",
          "   if(c->mapper==4 && c->prg_size==524288) return 0x7d;\n   if(c->mapper==5 && c->prg_size==1048576) return 0x84;"),
         (" if(c->mapper==4 && c->wiring==1 && c->prg_size==262144", """ if(c->mapper==165 && c->wiring==2 && c->prg_size==524288 && c->chr_size==131072 &&
    ((c->format==NES_INES && c->work_ram<=1) ||
     (c->format==NES_20 && !c->submapper && c->work_ram==0x70 && c->pattern_ram==6)))return 0x8e;
 if(c->mapper==4 && c->wiring==1 && c->prg_size==262144"""))
    edit(src, "nes_menu_diagnostic.c",
         ('[0x8d-0x7c]="vrc6",', '[0x8d-0x7c]="vrc6", [0x8e - 0x7c]="m165",'))
    edit(src, "nes_mmc479.h", ("nes_board_id==0x7d || nes_board_id==0x82",
                               "nes_board_id==0x8e || nes_board_id==0x7d || nes_board_id==0x82"))
    edit(src, "nes_savefile.h", ("if(nes_board_id==0x88)", "if(nes_board_id==0x88 || nes_board_id==0x8e)"))
    edit(src, "nes_savefile.c", ("(nes_board_id==0x87 && id.rom_bytes==0xa0000u)",
          "((nes_board_id==0x87 || nes_board_id==0x8e) && id.rom_bytes==0xa0000u)"))
    if mode=="debug":
        for name in ("nes_checkpoint112.c", "nes_menu_diagnostic.c"):
            edit(src,name,("debug1080","debug1081"))
        edit(src,"nes_checkpoint112.c",("DEBUG1080","DEBUG1081"))
        edit(src,"nes_budget210.c",("edition=1080","edition=1081"))
    (src/"nes_h1_stm32.c").touch()


def verify(mode):
    raw=ROM.read_bytes()
    h=raw[:16]
    size=len(raw)-16
    assert h.hex()=="4e45531a201052a00000000000000000" and size==0xa0000
    src=OUT/mode/"link/src"
    m=Machine(src,drive(raw))
    m.u.mem_map(0xe000e000,4096)
    addr=0x0807fc00
    prior=Machine(PRIOR/mode/"link/src",drive(raw))
    prior.u.mem_write(addr,h)
    assert prior.call("nes_image_id",addr,len(raw))==0
    def header(data, n=len(raw)):
        m.u.mem_write(addr,bytes(data))
        return m.call("nes_image_id",addr,n)
    assert header(h)==PROFILE and not header(h,len(raw)-1)
    old_profiles=set()
    for file in ROM.parent.glob("*.nes"):
        if file==ROM:
            continue
        with file.open("rb") as stream:
            other=stream.read(16)
        if len(other)!=16:
            continue
        length=file.stat().st_size
        prior.u.mem_write(addr,other)
        old=prior.call("nes_image_id",addr,length)
        new=header(other,length)
        if file==FF3_NES2:
            assert old==0 and new==0x7d
        elif old or new!=PROFILE:
            assert new==old,(file.name,old,new)
        else:
            assert (other[6]>>4 | (other[7]&0xf0))==165
        if old:
            old_profiles.add(old)
    for field,value in ((6,0x50),(6,0x56),(7,0xa1),(8,2),(9,1),(5,0x20)):
        other=bytearray(h)
        other[field]=value
        assert not header(other)
    ext=bytearray(h)
    ext[7]=0xa8
    ext[10:12]=bytes([0x70,6])
    assert header(ext)==PROFILE
    for field,value in ((8,0x10),(10,0x90),(11,5)):
        other=ext.copy()
        other[field]=value
        assert not header(other)
    m.u.mem_write(addr,b"0:/test.nes\0")
    assert m.call("nes_menu_select_rom",addr)==1
    assert bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0]==b"/sd2snes/nes-m165.bi3"
    crc=zlib.crc32(raw)
    firmware=(src/"obj-nes-100/firmware.stm").read_bytes()
    body,check,inv=struct.unpack_from("<III",firmware,8)
    assert firmware[:4]==b"STM3" and body+512==len(firmware)<=212992 and zlib.crc32(firmware[512:])==check==~inv&0xffffffff
    for suffix in ("progress","game-last","stop","frame"):
        assert (f"nes-{suffix}-debug1081".encode() in firmware)==(mode=="debug")
    result=dict(sha256=digest(firmware),flash=len(firmware),rom_crc32=f"{crc:08x}",prior_profile=0,profile=PROFILE,
                preserved_profiles=sorted(old_profiles),
                state_bytes=state(PROFILE,crc,size,2146*8,root=OUT,mode=mode),battery_bytes=8192)
    if mode=="debug":
        assert debug_crc(raw,OUT,PROFILE)==1
        result["validated_pages"]=size//256
    else:
        result["launch"]=run(PROFILE,OUT,1,raw=raw,image="/sd2snes/nes-m165.bi3")
    (OUT/f"arm-{mode}.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


def verify_vrc4():
    raw=(ROM.parent/"WaiwaiWorld 2 (K).nes").read_bytes()
    assert len(raw)==16+0x60000 and zlib.crc32(raw)==0x20f150ff
    slots={}
    for mode in ("release","debug"):
        slots[mode]=state(0x83,zlib.crc32(raw),len(raw)-16,21264,root=OUT,mode=mode)
    slots["launch"]=run(0x83,OUT,1,raw=raw,image="/sd2snes/nes-m21.bi3")
    (OUT/"vrc4-arm.json").write_text(json.dumps(slots,indent=2)+"\n")
    print(slots)


def verify_ff3(root=OUT):
    raw=FF3_NES2.read_bytes()
    legacy=(ROM.parent/"Final Fantasy III (J) [!].nes").read_bytes()
    payload_sha=hashlib.sha256(raw[16:]).hexdigest()
    assert len(raw)==16+0x80000 and raw[16:]==legacy[16:]
    assert payload_sha=="7ff89b50156b6f5b3d78d3d2eeec8a9221d9f7b18f8350abf89b7867a205f710"
    crc=zlib.crc32(raw)
    legacy_crc=zlib.crc32(legacy)
    assert crc==0x4ea1e076 and legacy_crc==0x170163f1
    result=dict(prg_sha256=payload_sha,crc32=f"{crc:08x}",legacy_crc32=f"{legacy_crc:08x}",state_bytes={})
    for mode in ("debug","release"):
        old=Machine(PRIOR/mode/"link/src",drive(raw))
        m=Machine(root/mode/"link/src",drive(raw))
        m.u.mem_map(0xe000e000,4096)
        addr=0x0807fc00
        def header(machine, data, size=len(raw)):
            machine.u.mem_write(addr,bytes(data[:16]))
            return machine.call("nes_image_id",addr,size)
        assert header(old,raw)==0 and header(old,legacy)==header(m,legacy)==header(m,raw)==0x7d
        assert not header(m,raw,len(raw)-1)
        for byte,value in ((6,0x40),(8,0x10),(10,0x90),(11,6),(12,1)):
            changed=bytearray(raw[:16])
            changed[byte]=value
            assert not header(m,changed)
        m.u.mem_write(addr,b"0:/test.nes\0")
        assert m.call("nes_menu_select_rom",addr)==1
        path=bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0]
        assert path==b"/sd2snes/nes-chrram.bi3"
        result["state_bytes"][mode]=state(0x7d,crc,0x80000,21264,root=root,mode=mode)
    assert debug_crc(raw,root,0x7d)==1
    assert debug_crc(raw,root,0x7d,legacy_crc)==0
    result.update(debug_crc_pages=2048,rejected_other_container_crc=True,battery_bytes=8192,
                  launch=run(0x7d,root,1,raw=raw,image=path.decode()))
    (root/"ff3-nes2-arm.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__=="__main__":
    if sys.argv[1:]==["verify-vrc4"]:
        verify_vrc4()
    elif sys.argv[1:]==["verify-ff3"]:
        verify_ff3()
    else:
        action, mode=sys.argv[1:]
        assert mode in ("debug","release")
        {"prepare":prepare,"verify":verify}[action](mode)
