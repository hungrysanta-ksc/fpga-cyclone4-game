# SPDX-License-Identifier: MIT
"""Compare the 1306/1308 regression data with the new cold polling policy."""
import sys,json
from unittest.mock import patch
from stage_nes_slots1309 import ROOT,link
import galaga1306 as px
import wire_galaga1306 as spi
import wait_galaga1306 as timing
import package_galaga1306 as pkg

def compare(trial):
    data=pkg.a.read(ROOT/trial/'switch.json')
    old=pkg.a.read(px.ROOT/'trial06/switch.json')
    # This peer retires at the first E0. In the first two frames the
    # borrowed block count is now 4 instead of 17. No other delta is allowed.
    for v in old.values():
        v['new20']['ahead']-=2*(17-4)
    assert data==old
    assert pkg.a.read(ROOT/trial/'pixels.json')==pkg.a.read(px.ROOT/'trial06/pixels.json')

def run(trial,reuse=False):
    source,stream=px.ROOT,px.pictures
    def original():
        with patch.object(px,'ROOT',source):
            yield from stream()
    if not reuse:
        with patch.object(px,'link',link),patch.object(px,'ROOT',ROOT),patch.object(px,'pictures',original):
            px.pixels(trial)
        with patch.object(spi,'link',link),patch.object(spi,'ROOT',ROOT):
            spi.main(trial)
    compare(trial)
    with patch.object(timing,'link',link):
        timing.trace(trial,spi.layout())
    with patch.object(pkg,'link',link),patch.object(pkg,'ROOT',ROOT):
        pkg.checks(trial)
    p=ROOT/trial/'checks.json'
    data=json.loads(p.read_text())
    data['edition']=1309
    p.write_text(json.dumps(data,indent=2))
    print('PASS 1309',flush=True)

if __name__=='__main__':run(sys.argv[1],sys.argv[2:]==['--reuse'])
