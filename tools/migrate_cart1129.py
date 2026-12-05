"""Write 1128 slots and reboot the new linked firmware with the same FAT."""
from prepare_cart1129 import *
from check_ff12_slot1066 import boot,load,fat16
from check_surom1085 import classify
from hashlib import sha256
import json

def migrate():
    report={}
    for key,(_,crc) in GAMES.items():
        if key=='momo':continue
        old=UN.with_name('nes-cart'+str(dict(duck=1110,argos=1116).get(key,1123)))
        data=(old/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264
        for mode in ('release','debug'):
            disk=fat16()
            for root in (PRIOR,OUT):
                m=boot(root,mode,disk,rom(key).name)
                raw=rom(key).read_bytes()
                ident=classify(m,raw[:16],len(raw))
                assert ident==({'air':0xa4,'contra':0xa5,'duck':0x9a,'argos':0x9d}[key] if root==PRIOR else CARTS[GAMES[key][0]][0])
                m.rom(crc)
                m.u.mem_write(m.sym['nes_board_id'],bytes([ident]))
                m.u.mem_write(m.sym['nes_cart_battery'],bytes([raw[6]&2]))
                m.u.mem_write(m.sym['nes_cart_bytes'],(len(raw)-16).to_bytes(4,'little'))
                m.state=bytearray(len(data))
                m.battery=bytearray(8192)
                if root==PRIOR:
                    m.flags=0
                    m.state[:]=data
                    assert m.call('nes_menu_state_io',1,0,live=True)==1 and m.writes
                    assert m.call('nes_menu_state_resume')==1
                else:
                    assert load(m,0) and not m.flags and not m.writes and m.state==data
                    report.setdefault(key,{})[mode]=sha256(m.state).hexdigest()
    (OUT/'migration.json').write_text(json.dumps(report))
    print('PASS 1128 -> 1129',list(report))

if __name__=='__main__':migrate()
