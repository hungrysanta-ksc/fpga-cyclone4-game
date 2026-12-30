# SPDX-License-Identifier: MIT
from check_cart1459 import games,crcs,rom,ARM
from check_cart_state1059 import state
from saves1458_test import Bank,fat16,directory
from pathlib import Path
import sys
from struct import pack

def load_mother(save,mode):
    raw=save.read_bytes()
    disk=fat16()
    def boot():
        m=Bank(ARM/mode,disk,crcs['mother'],'0:/'+rom(crcs['mother']).name)
        m.u.mem_write(m.sym['nes_board_id'],b'\x87')
        m.u.mem_write(m.sym['nes_cart_bytes'],pack('<I',0xa0000))
        m.state=bytearray(1890*8)
        m.battery=bytearray(8192)
        return m
    for bank in range(2):
        m=boot()
        m.battery[:]=raw[36:]
        m.battery[-1]^=1-bank
        assert m.call('nes_menu_state_io',0,0,live=True)==1
        assert m.call('nes_menu_state_resume')==1
    pos=directory(disk)['/sd2snes/saves/nes/'+save.name]
    assert disk[pos:pos+len(raw)]==raw
    m=boot()
    assert m.call('nes_menu_state_io',0,1,live=True)==1
    assert not m.writes and m.battery==raw[36:]
    assert m.call('nes_menu_state_resume')==1
    print('PASS',mode,'Mother SRAM b',flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):
        load_mother(Path(sys.argv[1]),mode)
        for key,(chip,name,words) in games.items():
            size=rom(crcs[key]).stat().st_size-16
            assert state(chip,crcs[key],size,words*8,root=ARM,mode=mode,has_battery=True,
                         header_battery=True,check_lengths=True)==words*8
            print('PASS',mode,key,words,flush=True)
