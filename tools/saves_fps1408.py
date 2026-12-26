# SPDX-License-Identifier: MIT
"""Check linked SAVE, restart with the same virtual FAT and LOAD. No user saves."""
from check_fps1408 import *
from check_cart_state1059 import state

def saves(root,k,gameplay=None):
    chip,name,words=GAMES[k]
    raw=rom(k).read_bytes()
    for mode in ['debug','release']:
        size=8*words
        assert state(chip,crc32(raw),len(raw)-16,size,root=root,battery_bytes=256 if k=='jump' else 16384 if k=='chaos' else 8192,
              gameplay=gameplay,mode=mode,has_battery=True,header_battery=True,check_lengths=True)==(size if gameplay is None else gameplay)
        print('PASS',mode,k,size,flush=True)

if __name__=='__main__':
    bad=[]
    paths=dict(jp='replayjp2/cocoron',jump='third/jump440',adv='playall/adv1860',chaos='playall/chaos1860',jk='playall/dqk')
    active='--gameplay' in sys.argv
    if active:sys.argv.remove('--gameplay')
    for k in sys.argv[2:] or GAMES:
        try:saves(OUT/sys.argv[1],k,(OUT/(paths[k]+'-gameplay.bin')).read_bytes() if active else None)
        except Exception:
            traceback.print_exc()
            bad.append(k)
    if bad:raise SystemExit(str(bad))
