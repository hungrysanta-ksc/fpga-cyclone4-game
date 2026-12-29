"""Physical 1058 captures and 1059 linked FAT/ARM save across a card restart."""
import json
import re
import struct
from pathlib import Path
from statistics import median
from check_ff3_sd1043 import Machine, fat16
import check_carts1056 as cart
from prepare_cart_state1059 import BASE, OUT


def traces():
    result={}
    for frame in (Path.home()/"Downloads").glob("nes-frame-debug1058-*.bin"):
        data=frame.read_bytes()
        magic,edition,_,count,_,_,stride,_=struct.unpack_from("<8H",data)
        assert (magic,edition,stride)==(0x9001,1058,60) and count<=80
        text=frame.with_name(frame.name.replace("frame","game-last")).with_suffix(".txt").read_text()
        rec=dict(re.findall(r"(\w+)=([\w]+)",text))
        assert all(rec[k]=="1" for k in ("start","stop","base")) and rec["rom"]==rec["err"]=="0"
        progress=frame.with_name(frame.name.replace("frame","progress")).with_suffix(".txt").read_bytes()
        stop=frame.with_name(frame.name.replace("frame","stop")).read_bytes()
        tail=[]
        for i in range(count):
            r=struct.unpack_from("<6H4B",data,16+i*stride)
            if r[0]>=5500 and r[8]&3==3:tail.append(r)
        result[rec["id"]]=dict(opening=int(rec["w1"]),demo=int(rec["w2"]),displayed55=struct.unpack_from("<H",data,4816)[0],
            ack_samples=len(tail),no_map_dirty=sum(r[7]==0 for r in tail),
            input_to_ack_ms=round(median((r[3]-r[4])*512/84000 for r in tail),2) if tail else None,
            progress_bytes=len(progress),stop_bytes=len(stop))
    assert result.keys()=={"82","83","84"}
    return result


def state(board,crc,rom_size,size,root=None,battery_bytes=8192,mode="release",*,has_battery=None,gameplay=None,restore_root=None,other_cart=None,check_lengths=False,header_battery=None,expect_sync=False):
    disk=fat16()
    def boot():
        machine=Machine((restore_root if restore_root is not None and restoring else root or OUT)/mode/"link/src",disk)
        from unicorn import UC_HOOK_CODE
        from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR
        delay=machine.sym["delay_us"] & ~1
        machine.u.hook_add(UC_HOOK_CODE,lambda u,*_: u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR)),None,delay,delay)
        machine.rom(crc)
        machine.u.mem_write(machine.sym["nes_board_id"],bytes([board]))
        if 'nes_cart_battery' in machine.sym:
            # Some profiles persist work RAM even when iNES byte 6 has no battery flag.
            flag=has_battery if header_battery is None else header_battery
            machine.u.mem_write(machine.sym['nes_cart_battery'],bytes([2 if flag else 0]))
        machine.u.mem_write(machine.sym["nes_cart_bytes"],struct.pack("<I",rom_size))
        machine.battery=bytearray(battery_bytes)
        machine.state=bytearray(size)
        # Match nes_restore_boot_battery's BOOT_HOLD gate, including
        # mapper 165 (0x8e & 0xf7 == 0x86) on both CHR geometries.
        if board in (0x8e,0x91,0xb6,0xb8,0xb9,0xbb,0xbe,0xbf,0xc1,0xc7,0xc8):machine.flags=3
        return machine
    if gameplay is None:
        payload=bytearray((i*31+(i>>8))&255 for i in range(size))
        payload[:8]=struct.pack("<II",0,size//4)
        payload[14]&=252
    else:
        assert len(gameplay)==size and struct.unpack_from("<I",gameplay,4)[0]==size//4
        payload=bytearray(gameplay)
    restoring=False
    m=boot()
    m.state[:]=payload
    assert m.call("nes_menu_state_io",1,0,live=True,instructions=120000000*max(1,size//65536))==1 and m.writes>0
    assert m.call("nes_menu_state_resume")==1
    if has_battery is None:
        has_battery=board in (0x7d,0x7e,0x83,0x84,0x85,0x86,0x87,0x88,0x8a,0x8c,0x8e,0x8f,0x90,0x91,0x92,0xbe,0xbf,0xc0,0xc1)
        if board==0x85 and header_battery is not None:has_battery=bool(header_battery)
    if has_battery:
        battery=bytes((i*11+i//128+i//8192)&255 for i in range(battery_bytes))
        m.battery[:]=battery
        assert m.call("nes_menu_state_io",0,0,live=True,instructions=120000000*max(1,battery_bytes//8192))==1
        restoring=True
        m=boot()
        assert m.call("nes_restore_boot_battery",instructions=180000000*max(1,battery_bytes//8192))==1
        if expect_sync or (board in (0x88,0x9f,0xa0) and "rendezvous1404" in m.sym):
            # These MXR boots defer RESUME until the SNES is ready. Exercise
            # the same call here. The stage handshake has a separate test.
            assert m.flags==0x43 and m.u.mem_read(m.sym["rendezvous1404"],1)==b"\x01"
            assert m.call("nes_menu_state_resume")==1
        assert m.flags==0 and m.battery==battery and not m.writes
    else:
        assert m.call("nes_menu_state_io",0,0,live=True,instructions=120000000*max(1,battery_bytes//8192))==0xffffffff
    restoring=True
    m=boot()
    m.u.mem_write(m.sym["ff3_next_slot"],b"\1")
    assert m.call("nes_restore_boot_battery",instructions=180000000*max(1,battery_bytes//8192,size//65536))==1
    assert m.flags==0 and m.state==payload and not m.writes
    if check_lengths:
        # Fat16 test disk, one valid bank. Change only its directory entry
        # length; a truncated tail must not cause a partial write to the core.
        for slot,n in [(1,size)]+([(0,battery_bytes)] if has_battery else []):
            offsets=[p for p in range(129*512,len(disk),32)
                     if disk[p+8:p+11]==b"NSV" and struct.unpack_from("<I",disk,p+28)[0]==n+36]
            assert len(offsets)==1,offsets
            for cut in (1,min(n,8192)):
                struct.pack_into("<I",disk,offsets[0]+28,n+36-cut)
                bad=boot()
                rc=bad.call("nes_menu_state_io",slot,1,live=True)
                assert rc==0xffffffff and not bad.writes and not any(bad.state) and not any(bad.battery), (slot,cut,rc)
            struct.pack_into("<I",disk,offsets[0]+28,n+36)
    if other_cart is not None:
        # Hold CRC constant. Some boards share a ROM size but not a slot size.
        other_id,other_size=other_cart
        assert other_size!=rom_size or other_id!=board
        alt=boot()
        alt.u.mem_write(alt.sym["nes_board_id"],bytes([other_id]))
        alt.u.mem_write(alt.sym["nes_cart_bytes"],struct.pack("<I",other_size))
        # New filename -> MISSING. Existing filename with wrong length -> IO.
        expected=0 if other_size!=rom_size else 0xffffffff
        assert alt.call("nes_menu_state_io",1,1,live=True)==expected
        assert not alt.writes and not any(alt.state)
    m.rom(crc^1)
    assert m.call("nes_menu_state_io",1,1,live=True)==0
    return bytes(m.state) if gameplay is not None else size


if __name__=="__main__":
    import sys
    if "vrc" in sys.argv: OUT=OUT/"vrc"
    cart.OUT=OUT
    result=dict(physical=traces())
    ref=json.loads((BASE.parent/"nes-carts1056/reference.json").read_text())
    result["header"]={name:cart.headers(name,ref) for name in ("debug","release")}
    if "vrc" in sys.argv: result["vrc_state"]=state(0x83,0x20f150ff,0x60000,21264)
    result["states"]=[state(0x82,0xca40be7e,0x80000,21264),state(0x84,0x9ac62bb9,0x100000,22280)]
    result["battery"]=cart.battery()
    import check_cart_stage1057 as stage
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    result["release_guard"]="timer wrap and reset exit"
    cart.check(Path.home()/"Downloads/test")
    (OUT/"checks.json").write_text(json.dumps(result,indent=2))
    print(result)
