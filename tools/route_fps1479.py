# SPDX-License-Identifier: MIT
"""Use only local ROMs, read-only state copies and a synthetic FAT disk."""
from arm_fps1479 import BASE,OUT
from board_fps1471 import REVIEW
from nes_library1458 import rom,save
from targets_cart1457 import route
from check_surom1085 import state
from unittest.mock import patch
import check_save1469 as journal
import check_fps1408 as linked
import sys,json


def check(trial):
    root=OUT/trial
    games=json.loads((REVIEW/'games.json').read_bytes())
    enabled=set(json.loads((root/'selectors.json').read_bytes()).values())
    routes={}
    for i,(k,crc,_) in games.items():
        if k not in enabled:continue
        raw=rom(crc).read_bytes()
        for mode in ('debug','release'):
            assert route(root/mode/'link/src',raw)==(int(i),k)==route(BASE/'final'/mode/'link/src',raw)
        routes[i]=k
    for k,i,crc,words in [('mn4',152,0xdbb3bc30,2658),('m36',124,0xa86bdda9,2658),('sh2u',142,0x680b27f3,2146),('vrc6',141,0x871fd397,2658),('v47',162,0x1f590c8c,2658),('f7u',166,0x15f9a645,2658)]:
        with patch.multiple(linked,GAMES={k:(i,k,words)},rom=lambda _:rom(crc)):
            linked.check(root,k,trace=True)
        assert routes[str(i)]==k
    class Root:
        def __truediv__(self,s):return root
    for mode in ('debug','release'):
        states=[]
        for crc,i,slot,generation in [(0xdbb3bc30,152,1,1),(0xdbb3bc30,152,1,2),(0xa86bdda9,124,1,2),(0xa86bdda9,124,1,3),(0x15f9a645,166,1,4),(0x871fd397,141,1,4),(0x1f590c8c,162,1,1),(0x1f590c8c,162,2,2),(0x1f590c8c,162,2,3),(0x1f590c8c,162,3,1),(0x1f590c8c,162,4,1)]:
            raw=rom(crc).read_bytes()
            battery=bool(raw[6]&2)
            # 0x7c persists WRAM even with the battery bit off (cart_flags1311).
            game=save(crc,slot,generation).read_bytes()[36:]
            assert len(game)==21264
            assert state(i,crc,len(raw)-16,len(game),root=root,mode=mode,has_battery=battery or i==0x7c,
                     gameplay=game,header_battery=battery,check_lengths=True)==game
            states.append([i,slot,generation,len(game)])
        print('PASS',mode,states,flush=True)
        with patch.object(journal,'OUT',Root()):r=journal.check(mode)
        r['renamed_sram']['1479']=r['renamed_sram'].pop('1469')
        r['states']=states
        (root/(mode+'-save.json')).write_text(json.dumps(r,indent=2))
    (root/'routes.json').write_text(json.dumps(routes,indent=2))


if __name__=='__main__':check(sys.argv[1])
