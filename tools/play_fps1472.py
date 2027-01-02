# SPDX-License-Identifier: MIT
from rtl_fps1472 import OUT
from nes_library1458 import rom
from unittest.mock import patch
import play_boards1333 as bat
if __name__=='__main__':
    with patch.multiple(bat,CAP=OUT/'bat',rom=lambda _:rom(0x15f9a645)):
        if not (OUT/'bat/bat1600.trace').exists():bat.capture('bat',1600)
    from play_fps1470 import ref,CRC,save
    with patch.multiple(ref,slot=lambda:save(CRC,2,3).read_bytes()[36:],rom=lambda _:rom(CRC)):
        run=ref.ref.run_script
        def resume(*args,**kwargs):
            # This slot stopped after a single-byte PHA at F8F9. Verify it in Lua.
            path=OUT/'water/tests/nes-functional/resume.lua'
            path.write_text(path.read_text().replace('local pc=bits(1,0,65535)-2','local pc=bits(1,0,65535)-1'))
            return run(*args,**kwargs)
        with patch.object(ref.ref,'run_script',resume):
            ref.capture(OUT/'water','false',1402)
