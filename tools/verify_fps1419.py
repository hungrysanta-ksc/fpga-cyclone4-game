# SPDX-License-Identifier: MIT
from unittest.mock import patch
import verify_fps1418 as previous
import check_fps1418 as checks
import handshake_fps1418 as handshake
import probes_fps1418 as probes
from replay_fps1419 import OUT,ARM,BASE,profile
from concurrent.futures import ProcessPoolExecutor
import sys,json

def check(key):
    with patch.multiple(checks,ARM=ARM,OUT=OUT):
        checks.check(key)

if __name__=='__main__':
    if sys.argv[1:]==['matrix']:
        with ProcessPoolExecutor(3) as pool:
            list(pool.map(check,['debug','release','routes',*checks.prev.GAMES]))
    else:
        with patch.multiple(previous,ARM=ARM,BASE=BASE,OUT=OUT,root=profile):
            previous.verify()
        with patch.object(probes,'ARM',ARM):
            probes.test('entry',1095,2,7,1419)
            probes.test('wipe',4947,7,0,1419)
        a,b=[handshake.check(ARM,m) for m in ('debug','release')]
        assert a==b
        (ARM/'handshake.json').write_text(json.dumps(a,indent=2))
        print('PASS handshake')
