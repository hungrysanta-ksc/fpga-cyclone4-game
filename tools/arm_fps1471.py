# SPDX-License-Identifier: MIT
"""Bind the additional ordinary-line capability to qualified SD images."""
from board_fps1471 import BASE, OUT, REMAIN
from arm_review1468 import table,edit
from shutil import copytree
from unittest.mock import patch
import check_review1468 as review
import pins_fps1470 as pins
import json,sys,re


def prepare(trial,extra):
    assert set(extra)<=set(REMAIN)
    prior=json.loads((BASE/'trial/selectors.json').read_bytes())
    for mode in ('debug','release'):
        link=OUT/trial/mode/'link'
        copytree(BASE/'trial'/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1470','1471',c))
        ids={i:k for i,k in table(src).items() if k in extra or str(i) in prior}
        assert set(ids.values())==set(prior.values())|set(extra)
        assert min(ids)>=124 and max(ids)<202
        p=src/'nes_planner211.c'
        field=re.search(r'blank1470\[10\]=\{([^}]+)\}',p.read_text())[1]
        mask=int.from_bytes(bytes(int(x,16) for x in field.split(',')),'little')
        assert mask==sum(1<<(int(i)-124) for i in prior)
        mask=sum(1<<(i-124) for i in ids)
        edit(p,('{'+field+'}', '{'+','.join(hex(n) for n in mask.to_bytes(10,'little'))+'}'))
        for f in src.glob('nes_*.c'):f.touch()
        (OUT/trial/'selectors.json').write_text(json.dumps(ids,indent=2))


def collectors(trial):
    root=OUT/trial
    ids=json.loads((root/'selectors.json').read_bytes())
    _,pattern,pix=pins.b.pose('old',675,'fixed')
    with patch.object(pins,'OUT',OUT):
        for k in REMAIN:
            if k in ids.values():
                result=pins.check(root,k,pattern,pix,170 if k=='bnd' else None)
                (root/(k+'-pins.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    trial=sys.argv[1]
    if len(sys.argv)==2:prepare(trial,REMAIN)
    elif sys.argv[2]=='collectors':collectors(trial)
    elif sys.argv[2]=='band159':
        root=OUT/trial
        _,pat,pix=pins.b.pose('old',675,'fixed')
        ids=json.loads((root/'selectors.json').read_bytes())
        assert ids['169']=='bnd'
        with patch.object(pins,'OUT',OUT/'band159'):
            result=pins.check(root,'bnd',pat,pix,169)
            assert result['selector']==169
            (root/'band159-pins.json').write_text(json.dumps(result,indent=2))
    elif sys.argv[2] in ('debug','release'):
        with patch.object(review,'OUT',OUT):review.check(trial,sys.argv[2])
    else:prepare(trial,sys.argv[2:])
