# SPDX-License-Identifier: MIT
"""Preserve the actual post-recovery SRAM, card cache and tick phase at menu handoff."""
from menu_nes_live1264 import Base,lab,exercise,Path,json,sys
from arm_nes_live1264 import PERIOD

def apply(a,selection):
    if selection:
        # Isolate the browser's cartridge profile from any change in IRQ
        # phase. Re-enter at the same native_frames222 boundary as 1264.
        data=json.loads(Path(selection).read_text())["profile"]
        assert data==dict(nes_board_id=0x95,nes_cart_battery=2,nes_cart_bytes=393216,
                          nes_prg_bytes=262144,nes_trainer=0,nes_nr_vertical=0,
                          selected_rom="/SELECTED.NES",nes_board_file="/sd2snes/nes-m4b.bi3")
        for key,value in data.items():
            if isinstance(value,str):raw=value.encode()+b"\0"
            else:raw=value.to_bytes(4 if key.endswith("_bytes") else 1,"little")
            a.uc.mem_write(a.sym(key),raw)
        a.selected_profile=True

def capture(dest,offset,selection=None):
    lab.STACK=0x2000fd00
    a=Base(offset)
    apply(a,selection)
    exercise(a,dest)
    assert a.stopped and a.i==199 and a.cart==lab.MENU and a.cs is None
    (dest/"menu.bin").write_bytes(a.cart)
    (dest/"arm.ram").write_bytes(a.uc.mem_read(0x20000000,0x40000))
    tick=a.next_tick-(3*a.cost+a.wire)
    assert 0<tick<=PERIOD
    (dest/"tick.json").write_text(json.dumps(dict(offset=offset,next_tick=tick,elapsed=3*a.cost+a.wire)))

if __name__=="__main__":capture(Path(sys.argv[1]),int(sys.argv[2]),*sys.argv[3:])
