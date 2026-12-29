# SPDX-License-Identifier: MIT
"""Old split HUD and scrolling windows still use their existing conversions."""
import json
from unittest.mock import patch
from prepare_cart1446 import ARM,BASE,OUT,MODES
import replay_fps1444 as ff
import replay_fps1432 as dq

def main():
    checks={}
    with patch.object(ff,'ARM',ARM):
        for key in ('item','menu','boss'):
            a,b=(ff.run(key,ARM,m) for m in MODES)
            assert a==b
            checks[key]=a
    (OUT/'ff.json').write_text(json.dumps(checks))
    north=[dq.captured(2,i) for i in range(min(6,dq.COUNT))]
    crossing=[dq.motion(x,y,2) for x,y in [(0,0),(0,0),(0,-1),(0,-1),(0,-1),(0,-2),(0,-2),(1,-2),(1,-2),(2,-2),(2,-2),(2,-2)]]
    checks={}
    for name,frames in [('north',north),('turn',crossing)]:
        def run(arm,mode):
            player=dq.Trial(arm,mode,dq.layout(arm,mode))
            return dq.play(player,0x84,frames)
        prev=run(BASE,'release')
        a,b=(run(ARM,m) for m in MODES)
        assert a==b and b['pixels_sha256']==prev['pixels_sha256']
        checks[name]=b
        print('PASS',name,b['frames'])
    (OUT/'dq.json').write_text(json.dumps(checks))

if __name__=='__main__':main()
