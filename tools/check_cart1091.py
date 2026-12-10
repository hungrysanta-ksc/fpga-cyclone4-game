"""Exercise both final links on virtual SD, including Mickey outside the test folder."""
import json
from zlib import crc32
import check_cart1090 as c
import check_cart_stage1057 as stage
from prepare_cart1091 import OUT
from test_cart1091 import ROMS


def mickey(mode):
    raw=ROMS["mickey"].read_bytes()
    assert crc32(raw)==0xab824a1c
    m=c.Machine(OUT/mode/"link/src",c.drive(raw))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b"0:/test.nes\0")
    assert m.call("nes_menu_select_rom",0x0807fc00)==1
    path=bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0].decode()
    assert path=="/sd2snes/nes-tf.bi3" and m.u.mem_read(m.sym["nes_board_id"],1)[0]==0x89
    if mode=="debug":
        assert c.debug_crc(raw,OUT,0x89)==1
        return dict(verified_pages=(len(raw)-16)//256)
    return c.run(0x89,OUT,1,raw=raw,image=path,expected_prg_bytes=131072)


if __name__=="__main__":
    c.OUT=stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    for mode in ("debug","release"):
        result=c.select(mode)
        result["mickey"]=mickey(mode)
        print(mode,result["mickey"],flush=True)
        (OUT/(mode+".json")).write_text(json.dumps(result,indent=2))
