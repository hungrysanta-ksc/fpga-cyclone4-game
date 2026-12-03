"""Exercise the real ARM images through the virtual SD card and checkpoint port."""
import json
import struct
from zlib import crc32
from hashlib import sha256
from check_surom1085 import Machine, fat16, drive, classify, FOLDER, debug_crc, run
from check_ff12_slot1066 import boot
from prepare_cart1090 import OUT, PRIOR


def save(mode,raw):
    disk=fat16()
    def cold():
        m=boot(OUT,mode,disk,"Final Fantasy II.nes")
        m.rom(crc32(raw))
        m.u.mem_write(m.sym["nes_board_id"],bytes([0x80]))
        m.state=bytearray(6754*8)
        return m
    m=cold()
    data=bytearray((i*17+(i>>8))&255 for i in range(len(m.state)))
    data[:8]=struct.pack("<II",0,13508)
    data[14]&=252
    m.state[:]=data
    assert m.call("nes_menu_state_io",1,0,live=True,instructions=480000000)==1 and m.writes
    assert m.call("nes_menu_state_resume")==1
    battery=bytes((i^(i>>8)^(i>>13))&255 for i in range(32768))
    m.battery[:]=battery
    assert m.call("nes_menu_state_io",0,0,live=True,instructions=480000000)==1
    m=cold()
    assert m.call("nes_restore_boot_battery",instructions=720000000)==1 and m.battery==battery and not m.flags
    m=cold()
    m.u.mem_write(m.sym["ff3_next_slot"],b"\1")
    m.dark=72
    assert m.call("nes_restore_boot_battery",instructions=720000000)==1
    assert m.early==[0]*72 and m.state==data and not m.flags and not m.writes
    m.rom(crc32(raw)^1)
    assert m.call("nes_menu_state_io",1,1,live=True)==0
    return dict(battery=len(battery),slot=len(data),cold_status_retries=72)


def select(mode):
    old=Machine(PRIOR/mode/"link/src",fat16())
    new=Machine(OUT/mode/"link/src",fat16())
    profiles=set()
    count=0
    for file in FOLDER.glob("*.nes"):
        raw=file.read_bytes()
        prior=classify(old,raw[:16],len(raw))
        current=classify(new,raw[:16],len(raw))
        if crc32(raw)==0xcfb3ce5b:
            assert prior==0 and current==0x80
            ff2=raw
        else:
            assert prior==current,file.name
            count+=1
        if not current or current in profiles: continue
        profiles.add(current)
        m=Machine(OUT/mode/"link/src",drive(raw))
        m.u.mem_map(0xe000e000,4096)
        m.u.mem_write(0x0807fc00,b"0:/test.nes\0")
        assert m.call("nes_menu_select_rom",0x0807fc00)==1
        path=bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0].decode()
        if prior:
            base=Machine(PRIOR/mode/"link/src",drive(raw))
            base.u.mem_map(0xe000e000,4096)
            base.u.mem_write(0x0807fc00,b"0:/test.nes\0")
            assert base.call("nes_menu_select_rom",0x0807fc00)==1
            assert path.encode()==bytes(base.u.mem_read(base.sym["nes_board_file"],24)).split(b"\0")[0],file
        else:
            assert path=="/sd2snes/nes-sx16.bi3"
    for i,b in [(6,4),(7,1),(8,16),(10,1),(11,1)]:
        h=bytearray(ff2[:16])
        h[i]^=b
        assert not classify(new,h,len(ff2))
    assert not any(classify(new,ff2[:16],len(ff2)+n) for n in (-1,1))
    result=dict(unchanged=count,profiles=sorted(profiles),crc=f"{crc32(ff2):08x}",header=ff2[:16].hex())
    result["firmware_sha256"]=sha256((OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()).hexdigest()
    print(mode,"selection",result,flush=True)
    result["state"]=save(mode,ff2)
    print(mode,"state",result["state"],flush=True)
    if mode=="debug":
        assert debug_crc(ff2,OUT,0x80)==1
        result["verified_pages"]=2048
    else:
        result["launch"]=run(0x80,OUT,1,raw=ff2,image="/sd2snes/nes-sx16.bi3",
                             slot_replies=[bytes.fromhex("808200080000")]*2)
    return result


if __name__=="__main__":
    import check_cart_stage1057 as stage
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    for mode in ("debug","release"):
        p=OUT/f"{mode}.json"
        p.write_text(json.dumps(select(mode),indent=2))
