# SPDX-License-Identifier: MIT
from board_fps1409 import OUT,BASE,sys
from check_fps1408 import GAMES,check
from saves_fps1408 import saves
from routes_fps1408 import verify
from report_fps1408 import SCENES
import json
from concurrent.futures import ProcessPoolExecutor

def single(k):
    check(OUT/'arm01',k,trace=True)
    print(k,'linked',flush=True)
def save(k):
    saves(OUT/'arm01',k,(BASE/(SCENES[k][0]+'-gameplay.bin')).read_bytes())
def verify_all():
    results={m:verify(OUT/'arm01',m) for m in ('debug','release')}
    (OUT/'routes.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':
    if sys.argv[1]=='routes':verify_all()
    else:
        with ProcessPoolExecutor(2) as pool:
            list(pool.map(single if sys.argv[1]=='arm' else save,sys.argv[2:] or ('jp','chaos','jk','adv','jump')))
