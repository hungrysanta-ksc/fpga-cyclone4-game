"""Decode the physical report and replay its two journal files on each linked ARM."""
import argparse
import json
import re
import struct
import zlib
from pathlib import Path
from check_fire1083_battle import OUT, ROM, slot
from prepare_sh21083 import BASE


def physical(folder):
    report=(folder/'nes-game-last-debug1082.txt').read_text()
    assert all(k in report.split() for k in ('id=8e','crc=885f3408','rom=2','frames=71','gen=72','stop=1','base=1'))
    stops=(folder/'nes-stop-debug1082.bin').read_bytes()
    assert len(stops)==328 and stops[22]==1 and stops[32]==1
    def snapshot(off):
        hi,lo=struct.unpack_from('<II',stops,off)
        return hi<<32|lo
    fault=snapshot(12)
    ppu=snapshot(24)
    line,dot=ppu>>55,(ppu>>46)&511
    assert (line,dot)==(1,120) and (ppu>>42)&15==10
    assert fault==0xe701405fb2202fd9
    binary=(folder/'nes-frame-debug1082.bin').read_bytes()
    magic,edition,enabled,identity,serial,crc,count=struct.unpack_from('<6IH',binary)
    assert (magic,edition,enabled,identity,serial,count)==(0x31364d44,1082,0,0x885f3408,4,0)
    progress=(folder/'nes-progress-debug1082.txt').read_text()
    marks=dict((name,int(ms)) for name,ms in re.findall(r'stage=(\w+)[^\n]+?elapsed_ms=(\d+)',progress))
    assert marks['DISPLAY_NEXT']<marks['DISPLAY_STOPPED']<marks['STOP_DONE']<marks['MENU_PREPARED']
    return dict(fault_context=f'{fault:016x}',line=line,dot=dot,ppu_logical=hex((ppu>>18)&0x3fff),
                pending=hex((fault>>25)&0x3fffff),demand=hex(fault&0x1ffffff),age=(fault>>47)&255,
                error=2,displayed=71,generation=72,slot_serial=serial,slot_crc=crc,movement_rows=count,
                session_ms=marks['DISPLAY_STOPPED']-marks['DISPLAY_NEXT'],stop=True,base=True,menu_prepared=True)


def links(folder, *, debug=OUT, release=BASE, hardware=None):
    from check_ff12_slot1066 import boot,fat16,install,load,mount_file,ROOT_DIR,FIL,BUF,RAM
    from package_exrom1072 import debug_crc
    from check_nes_retail_return1054 import run
    from hashlib import sha256
    result={'hardware':physical(folder) if hardware is None else hardware}
    a=folder/'885f3408-a0000-1a-Fire Emble (1).nsv'
    b=folder/'885f3408-a0000-1b-Fire Emble.nsv'
    ser_a,_=slot(a)
    ser_b,body=slot(b)
    assert (ser_a,ser_b)==(3,4) and zlib.crc32(body)==result['hardware']['slot_crc']
    disk=fat16()
    def machine(root, mode, disk):
        m=boot(root,mode,disk,ROM.name)
        m.rom(0x885f3408)
        m.u.mem_write(m.sym['nes_board_id'],b'\x8e')
        m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',0xa0000))
        m.state=bytearray(17168)
        m.battery=bytearray(8192)
        return m
    m=machine(release,'release',disk)
    install(m,a.read_bytes(),b.name.replace('-1b-','-1a-'))
    assert mount_file(m,ROOT_DIR+b.name,10)==0
    m.u.mem_write(BUF,b.read_bytes())
    assert m.call('f_write',FIL,BUF,b.stat().st_size,RAM+256)==0
    assert m.call('f_close',FIL)==0
    for mode,root in [('debug',debug),('release',release)]:
        m=machine(root,mode,disk[:])
        assert load(m,72) and not m.flags and bytes(m.state)==body
        fw=(root/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        result[mode]=dict(slot_serial=ser_b,slot_bytes=len(body),flash=len(fw),sha256=sha256(fw).hexdigest())
    assert debug_crc(ROM.read_bytes(),debug,0x8e)==1
    result['menu']=run(0x8e,release,1,raw=ROM.read_bytes(),image='/sd2snes/nes-m165.bi3')
    assert result['menu']['menu_released'] and result['menu']['sd_writes']==0
    (debug/'links.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--pixels',action='store_true')
    args=parser.parse_args()
    if args.pixels:
        from check_fire1082 import pictures
        pictures(bus=True,out=OUT,prefix='battle',release=BASE)
    else:
        links(args.folder)
