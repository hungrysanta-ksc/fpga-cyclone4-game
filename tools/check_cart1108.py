"""Load the original 1107 file using 1108 FAT and checkpoint code on both links."""
from pathlib import Path
import struct,zlib
from prepare_cart1108 import OUT,PRIOR,ARGS,CARTS,rom
from check_ff12_slot1066 import boot,install,load,fat16
from check_cart1102 import linked,menu
from audit_cart1104 import audit

def physical():
    slot=Path.home()/'Downloads/5f212b6f-80000-1a-StarTropic.nsv'
    img=slot.read_bytes()
    assert len(img)==21300 and struct.unpack('<9I',img[:36])==(
        0x5353454e,1,0x5f212b6f,0x80000,1,21264,1,zlib.crc32(img[36:]),zlib.crc32(img[:32]))
    for mode in ('debug','release'):
        disk=fat16()
        def machine():
            m=boot(OUT,mode,disk,rom('star').name)
            m.rom(0x5f212b6f)
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x99]))
            m.u.mem_write(m.sym['nes_cart_battery'],b'\2')
            m.state=bytearray(21264)
            m.battery=bytearray(8192)
            return m
        install(machine(),img,slot.name)
        m=machine()
        assert load(m,0) and not m.flags and not m.writes and m.state==img[36:]
        print('PASS physical slot',mode,len(m.state),flush=True)
    return img[36:]

if __name__=='__main__':
    physical()
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for name in ('nes2','test'):
        audit(Path.home()/'Downloads'/name,OUT=OUT,PRIOR=PRIOR,count=30)
