"""Exercise actual launch paths including the renderer CRC and cold SRAM/slot restore."""
from zlib import crc32
import json
import check_cart1091 as old
from check_nes_shared794 import check
from prepare_cart1092 import OUT,renderer


def verify(mode):
    src=OUT/mode/"link/src"
    image=renderer()
    tests=[check(src,image,damage) for damage in (False,True)]
    assert [r["accepted"] for r in tests]==[True,False]
    assert all(r["required_crc"]==f"{crc32(image):08x}" for r in tests)
    print(mode,tests,flush=True)
    data=old.c.select(mode)
    data["gbc"]=tests
    data["mickey"]=old.mickey(mode)
    (OUT/(mode+".json")).write_text(json.dumps(data,indent=2))


if __name__=="__main__":
    old.OUT=old.c.OUT=old.stage.OUT=OUT
    old.stage.long_run()
    old.stage.reset_exit()
    for mode in ("debug","release"):
        verify(mode)
