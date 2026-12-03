"""Exercise both linked ARM profiles with a hardware slot and an RTL recapture."""
import json,struct
from check_ff12_slot1066 import boot,install,load,fat16
from check_namco1099 import check
from check_nes_shared794 import check as shared
from prepare_cart1092 import renderer
from prepare_namco1101 import OUT,PRIOR
from test_namco1101 import user_slot
from probe_namco1099 import GAMES
from package_nes_kirby1027 import digest


def roundtrip(mode,gameplay=None):
    disk=fat16()
    def start():
        m=boot(OUT,mode,disk,GAMES["you"])
        m.rom(0x390210b2)
        m.u.mem_write(m.sym["nes_board_id"],b"\x92")
        m.u.mem_write(m.sym["nes_cart_bytes"],struct.pack("<I",0x40000))
        m.state=bytearray(13192)
        m.battery=bytearray(8192)
        return m
    slot=user_slot()
    install(start(),slot,"390210b2-40000-1a-Youkai Dou.nsv")
    m=start()
    assert load(m,0) and not m.flags and not m.writes and m.state==slot[36:]
    if gameplay is not None:
        assert len(gameplay)==13192 and gameplay!=m.state
        m.state[:]=gameplay
        assert m.call("nes_menu_state_io",1,0,live=True)==1 and m.writes
        assert m.call("nes_menu_state_resume")==1
        m=start()
        assert load(m,0) and not m.flags and not m.writes and m.state==gameplay
    return digest(m.state)


if __name__=="__main__":
    results={}
    for mode in ("release","debug"):
        item=results[mode]=check(mode,OUT,PRIOR)
        item["slot"]=roundtrip(mode)
        item["gbc"]=[shared(OUT/mode/"link/src",renderer(),damage) for damage in (False,True)]
        assert [r["accepted"] for r in item["gbc"]]==[True,False]
    (OUT/"arm.json").write_text(json.dumps(results,indent=2)+"\n")
