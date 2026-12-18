# SPDX-License-Identifier: MIT
"""Exercise both final images with 1306's unchanged input, stop and graphics fixtures."""
import sys,json
from unittest.mock import patch
from stage_nes_slots1307 import trial,root,link
import galaga1306 as px
import wire_galaga1306 as spi
import wait_galaga1306 as timing
import package_galaga1306 as pkg

def check(ed):
    target=root(ed)/trial(ed)
    assert (target/'sense').exists()
    def current(_):return link(ed)
    # Reference pixels remain in the 1306 archive.
    def original():
        with patch.object(px,'ROOT',source):
            yield from stream()
    source,stream=px.ROOT,px.pictures
    with patch.object(px,'link',current),patch.object(px,'ROOT',root(ed)),patch.object(px,'pictures',original):
        px.pixels(trial(ed))
    assert pkg.a.read(target/'pixels.json')==pkg.a.read(source/'trial06/pixels.json')
    # Write the comparison to the new archive only.
    with patch.object(spi,'link',current),patch.object(spi,'ROOT',root(ed)):
        spi.main(trial(ed))
    assert pkg.a.read(target/'switch.json')==pkg.a.read(px.ROOT/'trial06/switch.json')
    with patch.object(timing,'link',current):
        timing.trace(trial(ed),spi.layout())
    with patch.object(pkg,'link',current),patch.object(pkg,'ROOT',root(ed)):
        pkg.checks(trial(ed))
    p=target/'checks.json'
    data=json.loads(p.read_text())
    data['edition']=ed
    p.write_text(json.dumps(data,indent=2))
    print('PASS',ed,flush=True)
if __name__=='__main__':check(int(sys.argv[1]))
