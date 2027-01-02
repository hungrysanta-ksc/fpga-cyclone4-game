# SPDX-License-Identifier: MIT
"""Bind the blank-line gate to every selector that shares a qualified image."""
from review_cart1468 import *
from prepare_cart1467 import CHIPS,edit
from targets_cart1457 import classify,Machine,route,fat16
from nes_library1458 import index
import re,sys

def table(src):
    text=(src/'nes_menu_diagnostic.c').read_text()
    names=re.search(r'char boards\[\]="([^"]+)',text)[1].replace('\\000','\0')
    offsets=re.search(r'path_offset\[78\]=\{([^}]+)',text)[1].split(',')
    assert len(offsets)==78
    paths={i:names[int(j):].split('\0')[0] for i,j in enumerate(offsets,124)}
    assert set(paths.values())==set(KEYS)|set(CHIPS)|{'uorom','unv'}
    return paths

def samples():
    src=BASE/'trial/release/link/src'
    m=Machine(src,fat16())
    matches={}
    for crc,(_,paths) in index().items():
        raw=paths[0].read_bytes()
        chip=classify(m,raw[:16],len(raw))
        if not chip or chip in matches:continue
        i,k=route(src,raw)
        assert i==chip and table(src)[chip]==k
        matches[i]=[k,crc,paths[0].name]
    (OUT/'games.json').write_text(json.dumps(matches,indent=2))

def arm(trial,extra,mode):
    link=OUT/trial/mode/'link'
    copytree(BASE/'trial'/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':
        for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/n,('1467','1468',c))
    boards=set(CHIPS)|set(extra)
    ids=[i for i,k in table(src).items() if k in boards]
    assert set(CHIPS.values()) <= set(ids) and {128,181} <= set(ids)
    p=src/'nes_planner211.c'
    old=re.search(r'bool certified1467=[^;]+;',p.read_text())[0]
    new='bool certified1467='+' || '.join('nes_board_id=='+hex(i) for i in ids)+';'
    edit(p,(old,new))
    for f in src.glob('nes_*.c'):f.touch()
    (OUT/trial/'selectors.json').write_text(json.dumps({i:table(src)[i] for i in ids},indent=2))

if __name__=='__main__':
    if sys.argv[1]=='samples':samples()
    elif sys.argv[1]=='all':arm('all',KEYS,'release')
    else:
        assert sys.argv[1]=='trial' and set(sys.argv[2:])<=set(PILOTS)
        for mode in ('debug','release'):arm('trial',sys.argv[2:],mode)
